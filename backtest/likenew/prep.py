"""Price panel of IPO shares only (split-adjusted) + yearly accounts -> /tmp/w/d.pkl"""
import os,glob,sys,re,calendar,pickle,numpy as np,pandas as pd,datetime as dt
from concurrent.futures import ProcessPoolExecutor
LAB=os.path.expanduser('~/lab'); sys.path[:0]=['/tmp/w','/home/user/nse-engine']; import core,scr
I=pd.read_csv('/tmp/w/ipos.csv',parse_dates=['listed','end'])
bad=I.co.str.contains('FPO|Withdrawn|InvIT|Trust',case=False,na=False)|I.typ.astype(str).str.contains('Withdrawn')
print('IPO list',len(I),'FPO/withdrawn out',bad.sum()); I=I[~bad|I.sym.isin(['RSL'])]; I['cur']=I.cur.replace({'SAATVIK':'SAATVIKGL','DCX':'DCXINDIA','SWSL':'SWSOLAR','OLAPP':'OLAELEC'}); I=I.drop_duplicates('cur')
c=core.cfg(); c['data']['path']=LAB; SC=core.symbol_changes(c)
al={s:s for s in I.cur}
for r in list(SC.itertuples())[::-1]:
    if r.new in al: al[r.old]=al[r.new]
def rd(f):
    x=pd.read_csv(f,dtype={'SYMBOL':str}); x=x[x.SYMBOL.isin(al)]; x=x.assign(date=pd.Timestamp(os.path.basename(f)[:8])); return x
def num(rows,h,*ns):
    for n in ns:
        for k,v in rows.items():
            if k.startswith(n):
                o={}
                for a,b in zip(h,v):
                    m=re.match(r'([A-Z][a-z]{2}) (\d{4})',a)
                    if m and b is not None: k_=list(calendar.month_abbr).index(m[1]); o[pd.Timestamp(int(m[2]),k_,calendar.monthrange(int(m[2]),k_)[1])]=b
                return o
    return {}
def acc(s):
    best=None
    for k in 'cs':
        p=f'{LAB}/pg/{s}.{k}.html'
        if not os.path.exists(p): continue
        t=open(p).read(); r,h=scr._table(t,'profit-loss'); b,hb=scr._table(t,'balance-sheet'); f,hf=scr._table(t,'cash-flow')
        o=dict(s=num(r,h,'sales','revenue'),np=num(r,h,'net profit'),eq=num(b,hb,'equity capital'),res=num(b,hb,'reserves'),cfo=num(f,hf,'cash from operating'))
        if len(o['np'])>=2 and (best is None or len(o['np'])>len(best['np'])+1): best=o
    return s,best
if __name__=='__main__':
    fs=sorted(glob.glob(LAB+'/raw/*.csv.gz')); fs=[f for f in fs if os.path.basename(f)>='2015']
    with ProcessPoolExecutor(4) as ex:
        X=pd.concat(list(ex.map(rd,fs,chunksize=50)),ignore_index=True); AC=dict(ex.map(acc,I.cur,chunksize=20))
    X['S']=X.SYMBOL.map(al); ds=pd.DatetimeIndex(sorted(pd.Timestamp(os.path.basename(f)[:8]) for f in fs))
    SP=[pd.read_csv(p,parse_dates=['ex_date']) for p in glob.glob(LAB+'/bc/*.csv')]; SP=pd.concat([s for s in SP if len(s)]); SP['S']=SP.symbol.map(al); SP=SP.dropna(subset=['S']).drop_duplicates(['S','ex_date'],keep='last')
    spl={k:g.set_index('ex_date').factor.to_dict() for k,g in SP.groupby('S')}
    D={}; log=[]
    for r in I.itertuples():
        x=X[X.S==r.cur]
        x=x[x.date>=(r.listed if pd.notna(r.listed) and (r.listed-r.end).days<=20 else r.end)].drop_duplicates('date',keep='last').set_index('date').sort_index()
        if len(x)<5: log.append((r.cur,'no prices',len(x))); continue
        if (x.index[0]-r.end).days>40: log.append((r.cur,'late start, left out',str(x.index[0].date()),str(r.end.date()))); continue
        issue=x.PREVCLOSE.iloc[0]; C=x.CLOSE.to_numpy(float); f=np.ones(len(x))
        for d,k in spl.get(r.cur,{}).items():
            i=x.index.searchsorted(d)
            if 0<i<len(x):
                if .6<C[i]/C[i-1]/k<1.6: f[i]=k
                else: log.append((r.cur,'split misfit',str(d.date()),k,round(C[i]/C[i-1],2)))
        ra=C[1:]/C[:-1]
        for i in np.nonzero(((ra<.7)|(ra>1.45))&(f[1:]==1))[0]: f[i+1]=ra[i] if not .5<ra[i]<2 else 1; log.append((r.cur,'gap, neutral day' if f[i+1]!=1 else 'gap left',str(x.index[i+1].date()),round(ra[i],2)))
        a=np.ones(len(x)); a[:-1]=np.cumprod(f[::-1])[::-1][1:]
        y=x[['OPEN','HIGH','LOW','CLOSE']].mul(a,axis=0); y['TV']=x.TOTTRDVAL; y['RAW']=x.CLOSE
        D[r.cur]=dict(px=y,issue=issue*a[0],acc=AC.get(r.cur),co=r.co)
    pickle.dump((ds,D),open('/tmp/w/d.pkl','wb')); print('shares',len(D),'with accounts',sum(v['acc'] is not None for v in D.values()),'rows',len(X)); print(*log,sep='\n')
