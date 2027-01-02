"""Idea 4: change in foreign / domestic-fund holding in the latest quarter (Screener pages), used from 21 days after the quarter end."""
import sys,os,re; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); from base import *
MON={k:i+1 for i,k in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}; D_=LAB+'/scrp/'; rows=[]
for f in os.listdir(D_):
    t=open(D_+f,encoding='utf-8',errors='replace').read(); a=t.find('<div id="quarterly-shp"'); b=t.find('<div id="yearly-shp"',a); t=t[a:b]; h=re.findall(r'data-date-key="[^"]*">\s*([A-Z][a-z]{2} \d{4})',t)
    for nm in('Promoters','FIIs','DIIs','Public'):
        k=re.search(nm+r'&nbsp;.*?</td>(.*?)</tr>',t,re.S)
        if not k: continue
        v=[x.replace('%','').replace(',','').strip() for x in re.findall(r'<td[^>]*>(.*?)</td>',k[1],re.S)]
        for q,x in zip(h,v):
            try: rows.append((f[:-5],nm,pd.Timestamp(int(q[-4:]),MON[q[:3]],1)+pd.offsets.MonthEnd(0),float(x)))
            except ValueError: pass
P=pd.DataFrame(rows,columns=['s','k','q','v']).pivot_table(index=['s','q'],columns='k',values='v',aggfunc='last').reset_index().sort_values(['s','q']); 
for k in('FIIs','DIIs','Promoters'): P[k]=P[k].fillna(0) if k!='Promoters' else P[k]; P['d'+k]=P.groupby('s')[k].diff()
gap=P.groupby('s').q.diff().dt.days; P=P[gap.between(80,100)]; P.to_pickle(LAB+'/shp.pkl')
Z=load(); D=Z['D']; F,Cf,Hf,Lf,Of=feats(Z); el=Z['el']; n=len(D); ix={s:i for i,s in enumerate(Z['S'])}; print('shares',P.s.nunique(),'quarters',P.q.nunique(),P.q.min().date(),P.q.max().date())
P['j']=P.s.map(ix); P=P.dropna(subset=['j']); P['j']=P.j.astype(int); P['d']=np.searchsorted(D.values,(P.q+pd.Timedelta(days=21)).values); P=P[P.d<n-22]; P=P[el[P.d,P.j]]; R=[]
P=P[P.groupby('q').j.transform('size')>=100]; print(P.groupby('q').size().to_dict())      # old quarters hold only a few stale pages
fw={h:fwd(Z,Cf,Of,h)[0] for h in(21,63)}
def add(nm,g):
    o=dict(rule=nm,cases=len(g))
    for h in(21,63):
        x=pd.Series(fw[h][g.d,g.j],index=g.index); a=P.assign(x=fw[h][P.d,P.j]).groupby('q').x.mean(); e=x-g.q.map(a)-.006; e=e.dropna(); z=e.groupby(g.q).mean(); o[f'lead{h}']=100*e.mean(); o[f't{h}']=z.mean()/z.std()*len(z)**.5; o[f'q_ahead{h}']=f'{(z>0).sum()}/{len(z)}'
    R.append(o)
up=(F['ma200']>0)&(F['ma50_200']>0); mom=pd.DataFrame(np.where(el&up,F['mom'],np.nan)).rank(axis=1,ascending=False).to_numpy()<=100; t=mom[P.d,P.j]
add('All shares',P)
for nm,k in(('Foreign','dFIIs'),('Domestic funds','dDIIs'),('Promoters','dPromoters')):
    for a in(.5,1,2): add(f'{nm} up {a}+ points',P[P[k]>=a])
    add(f'{nm} down 1+ points',P[P[k]<=-1]); add(f'{nm} up 1+, top-100 momentum',P[(P[k]>=1)&t])
add('Foreign and domestic both up 0.5+',P[(P.dFIIs>=.5)&(P.dDIIs>=.5)]); add('Foreign from near zero (<1%) to 1%+ more',P[(P.FIIs-P.dFIIs<1)&(P.dFIIs>=1)]); add('Top-100 momentum, all',P[t])
T=pd.DataFrame(R); T.to_csv('results/holding.csv',index=False,float_format='%.2f'); print(T.round(2).to_string())
