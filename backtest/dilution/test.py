"""Promoter rule versions in MID 10 and plain mid+small momentum. See RULES.md."""
from filings import *
import alerts,glob,collections
s=open(os.path.join(H_,'..','lab','sim.py')).read();from numba import njit
def rp(a,b):
    global s
    assert s.count(a)==1,a;s=s.replace(a,b)
rp('sigrow, ranks,','sigrow, ranks, KR,');rp('cache=True,','')      # KR = unfiltered list: a flagged holding stays while it ranks in the top 20
rp('''                if R[q]<0 or nT>=N: break
                for i in range(M):
                    if pj[i]==R[q]: T[nT]=R[q]; TW[nT]=W[s,q]; nT+=1; break''','''                if KR[s][q]<0 or nT>=N: break
                for i in range(M):
                    if pj[i]==KR[s][q]: T[nT]=KR[s][q]; TW[nT]=1.; nT+=1; break''');exec(s)
Cn=json.load(open(OUT));pos={str(x):i for i,x in enumerate(syms)}
P_=np.load(LAB+'/panel.npz',allow_pickle=True);RAW=pd.DataFrame(P_['RAW'][:,ks]).ffill(limit=10).to_numpy();Cc=pd.DataFrame(C).ffill(limit=10).to_numpy();AD=Cc/RAW
def adj(j,t):return AD[min(np.searchsorted(dates.values,np.datetime64(t),side='right')-1,nD-1),j]
SA=collections.defaultdict(set)
for f in glob.glob(LAB+'/sast/*.json'):
    for r in (json.load(open(f)) or {}).get('data') or []:
        x=(r.get('symbol') or '').strip()
        if x not in pos or (r.get('promoterType') or '').upper()!='Y' or re.search(r'inter.?se|gift|transmission|family|off.?market transfer',str(r.get('acquisitionMode')),re.I):continue
        sale=(r.get('acqSaleType') or '').lower().startswith('sale')
        try:SA[x].add((pd.Timestamp(alerts.pdate(r.get('timestamp') or r.get('sysTime'))),-float(r['totSaleShare']) if sale else float(r['totAcqShare'])))
        except Exception:pass
DROP,SOLD,NET,UNK=[np.zeros((len(sd),nS),bool) for _ in range(4)];DET={}
for x,ds in NEED.items():
    j=pos[x];r=rows(x)
    for i in np.searchsorted(dates[sd],ds):
        t=dates[sd[i]]
        NET[i,j]=sum(v for d,v in SA.get(x,()) if t-pd.Timedelta(days=90)<d<=t)<=-1
        k=last2(r,t)
        if not k or k[1][2]-k[0][2]>-1:continue
        DROP[i,j]=True;a,b=Cn.get(k[0][3]),Cn.get(k[1][3])
        if not a or not b or None in a or None in b:UNK[i,j]=SOLD[i,j]=True;continue
        p0,p1=a[0]/adj(j,k[0][1]),b[0]/adj(j,k[1][1]);t0=a[1]/adj(j,k[0][1]);sold=100*(p0-p1)/t0;SOLD[i,j]=not sold<1;DET[i,j]=(x,k,sold)
Z0=np.zeros_like(DROP);RULE={'no rule':Z0,'today: any drop':DROP|NET,'new: real selling only':SOLD|NET,'control: skip only dilution':DROP&~SOLD&~NET}
cg=lambda s:100*((s.iloc[-1]/s.iloc[0])**(365.25/(s.index[-1]-s.index[0]).days)-1);dd=lambda s:100*(s/s.cummax()-1).min()
S0=int(np.searchsorted(dates.values,np.datetime64('2018-07-02')));H='2022-06-30'
def bk(b,k,F):
    KR=topk(b);R=topk(np.where(F,np.nan,b));e=K['expo'];sr=-np.ones(nD,np.int64);s=SIG[k];s=s[ix[s]>=0];sr[s]=ix[s];fl=np.nonzero(np.diff(e)!=0)[0]+1;fl=fl[ix[fl]>=0];sr[fl]=ix[fl]
    return pd.Series(simulate(C,ST,sr,R,KR,np.ones(R.shape),e,K['GROW'],K['dgap'],aprl,yr-1,cost,cday,10,20,.25,S0,True,True,False,0)[0],dates)[S0:]
if __name__=='__main__':
    pd.set_option('display.width',200);rng=np.random.default_rng(5);DR=[None]+[rng.choice(nS,int(.15*nS),replace=False) for _ in range(16)];out=[]
    for nm,B in(('MID 10',M_),('mid+small top 10',S_)):
        base=None;res={}
        for r,F in RULE.items():
            T=[]
            for q in DR:
                b=B.copy()
                if q is not None:b[:,q]=np.nan
                n=(bk(b,0,F)+bk(b,10,F))/2;T.append([cg(n),cg(n[:H]),cg(n[H:]),dd(n)])
            res[r]=np.array(T)
        for r,T in res.items():out.append([nm,r,*T.mean(0).round(1),*T[0].round(1),int((T[:,0]>res['today: any drop'][:,0]).sum())])
    O=pd.DataFrame(out,columns='book rule all to22 after22 fall full full22 fullafter fullfall wins_vs_today'.split());O.to_csv(H_+'/results/books.csv',index=False);print(O.to_string())
    # what flagged shares did next, top 20 of each list, monthly signal days 0 and 10
    ev=[]
    for nm,B in(('MID 10',M_),('mid+small top 10',S_)):
        R=topk(B,20)
        for k in(0,10):
            for s_ in SIG[k]:
                i=ix[s_]
                if i<0 or i not in OK:continue
                J=[j for j in R[i] if j>=0]
                for h in(21,63):
                    if s_+1+h>=nD:continue
                    f=Cc[s_+1+h,J]/Cc[s_+1,J]-1;m=np.nanmean(f)
                    for j,v in zip(J,f):ev.append((nm,h,s_,j,'dilution' if DROP[i,j] and not SOLD[i,j] and not NET[i,j] else 'unknown' if UNK[i,j] else 'selling' if SOLD[i,j] or NET[i,j] else 'clean',100*(v-m),100*v,s_<np.searchsorted(dates.values,np.datetime64(H))))
    E=pd.DataFrame(ev,columns='book h s j kind lead ret early'.split())
    g=E.groupby(['book','h','kind']);X=g.agg(n=('lead','size'),shares=('j','nunique'),ret=('ret','mean'),lead=('lead','mean'),med=('lead','median'),fell20=('ret',lambda x:100*(x<=-20).mean()))
    X['t_by_share']=g.apply(lambda d:(lambda q:q.mean()/q.std()*len(q)**.5)(d.groupby('j').lead.mean()),include_groups=False);X['lead_early']=E[E.early].groupby(['book','h','kind']).lead.mean();X['lead_late']=E[~E.early].groupby(['book','h','kind']).lead.mean()
    print(X.round(1).to_string());X.round(2).to_csv(H_+'/results/after_flag.csv')
    print('flag-days: drop',DROP.sum(),'of these selling',(SOLD&~UNK).sum(),'dilution',(DROP&~SOLD).sum(),'no counts',UNK.sum(),'| net sold only',(NET&~DROP).sum())
    i=len(sd)-1;print('last signal',dates[sd[i]].date());R=topk(M_[i:i+1],30)[0]
    print([(q+1,str(syms[j]),'SOLD' if SOLD[i,j] or NET[i,j] else 'dilution' if DROP[i,j] else '') for q,j in enumerate(R) if j>=0])
