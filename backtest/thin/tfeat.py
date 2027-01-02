import numpy as np,pandas as pd,time,warnings;warnings.filterwarnings('ignore')
t=time.time();L='/root/lab';Z=np.load(L+'/tp.npz',allow_pickle=True);d=pd.DatetimeIndex(Z['d']);k=Z['k'];C=Z['C'].astype('float64');V=Z['V'];Q=Z['Q'].astype('float64');nD,nS=C.shape
names=pd.read_csv(L+'/names.csv',index_col=0,dtype=str)
RAT=np.array([1/2,1/3,2/3,1/5,2/5,3/5,1/4,1/10,1/6,1/20,1/11,1/8,3/4,1/25,1/50,1/100,1/12,1/15,1/21,1/16])
# ---- split / bonus factors: NSE list (lab panel) where the share is on NSE, else a fall no price band allows
X=np.load(L+'/nsef.npz',allow_pickle=True);nf=X['f'];nd=pd.DatetimeIndex(X['d']);ns={s:i for i,s in enumerate(X['s'])}
ff=pd.DataFrame(C).ffill();prev=ff.shift(1).to_numpy();lastd=pd.DataFrame(np.where(np.isfinite(C),np.arange(nD)[:,None],np.nan)).ffill().shift(1).to_numpy();gap=np.arange(nD)[:,None]-lastd
r=C/prev;cnt=np.cumsum(np.isfinite(C),0);f=np.ones_like(C);di=d.get_indexer(nd);done=0
onN=np.zeros(nS,bool);hasN=np.zeros((nD,nS),bool)
for j,s in enumerate(names.SYMBOL):
    i=ns.get(s) if isinstance(s,str) else None
    if i is None:continue
    w=np.nonzero(np.abs(nf[:,i]-1)>1e-4)[0]
    for a in w:
        b=di[a]
        if b>=0:
            # ex-day may show one day apart between exchanges; put it where the merged price gaps
            c=[x for x in(b,b+1,b-1) if 0<=x<nD and np.isfinite(r[x,j]) and abs(np.log(r[x,j]/nf[a,i]))<.35]
            if c:f[c[0],j]=nf[a,i];done+=1
    hasN[:,j]=False;onN[j]=True
    u=np.nonzero(np.isfinite(C[:,j]))[0]
vb=Z['vb'];hasN=(V-vb)>0
n1=n2=0
for a,j in zip(*np.nonzero(np.isfinite(r)&((r<.78)|(r>1.35))&(f==1))):
    if hasN[a,j] and V[a,j]>2e7 and r[a,j]>.57:continue       # liquid NSE share: a real move
    if cnt[a,j]<20 and gap[a,j]<=60:continue
    x=r[a,j];q=np.abs(np.log(x/RAT));m=q.argmin()
    if x<.78 and q[m]<.18:f[a,j]=RAT[m];n1+=1
    elif gap[a,j]<=60 or x>2.5 or x<.3:f[a,j]=x;n2+=1                            # outside any price band: capital reduction etc., neutral day
nfac=(np.abs(np.log(f))>.2).sum(0);print('shares with 5+ factors',(nfac>=5).sum(),names.SYMBOL[nfac>=5].tolist()[:40]);nup=(f>1.3).sum(0);nfac=np.where((nfac>=5)&(nup>=2),9,0);print('mixed lines',(nfac>0).sum());np.save(L+'/nfac.npy',nfac)
adj=np.ones_like(f);adj[:-1]=np.cumprod(f[::-1],0)[::-1][1:]
print('factors NSE',done,'ratio',n1,'neutral',n2,f'{time.time()-t:.0f}',flush=True)
A=C*adj;H=Z['H']*adj;Lo=Z['L']*adj;vw=np.where(Q>0,V/np.where(Q>0,Q,1),np.nan)*adj
vw=np.where(np.isfinite(vw)&(vw>=Lo*.97)&(vw<=H*1.03),vw,A)
rr=A/(pd.DataFrame(A).ffill().shift(1).to_numpy())-1
up=(A>=H*.9999)&(Lo>=H*.9999)&(rr>.015);dn=(A<=Lo*1.0001)&(H<=Lo*1.0001)&(rr<-.015)   # whole day at one price, up / down
Af=pd.DataFrame(A).ffill(limit=60)
# ---- spread: Abdi-Ranaldo on consecutive traded days
c=np.log(Af);h=pd.DataFrame((np.log(H)+np.log(Lo))/2)
hn=h.bfill(limit=10).shift(-1);tr=np.isfinite(C)
x=((c-h)*(c-hn)).where(pd.DataFrame(tr)).clip(-.04,.04)
sp=np.sqrt((4*x.rolling(250,min_periods=40).mean()).clip(lower=0)).shift(10)   # 10-day lag: no look-ahead
sgn=pd.Series(range(nD),index=d);me=sgn.groupby([d.year,d.month]).last().values
adv=pd.DataFrame(V).rolling(60).median();td=pd.DataFrame(tr.astype('float32')).rolling(60).mean();age=pd.DataFrame(cnt)
ret=np.log(Af).diff();vol=ret.rolling(252,min_periods=200).std()*252**.5;ma200=Af.rolling(200,min_periods=180).mean();hi=Af/Af.rolling(252,min_periods=200).max()
F=dict(adv=adv,td=td,sp=sp,vol=vol,ma200=ma200,hi=hi,P=Af,raw=pd.DataFrame(C).ffill(limit=60),r126=Af/Af.shift(126)-1,r252=Af/Af.shift(252)-1,adj=pd.DataFrame(adj))
first=np.argmax(tr,0)
np.savez(L+'/tf.npz',d=d.values,k=k,me=me,first=first,**{a:b.to_numpy()[me].astype('float32') for a,b in F.items()})
np.savez(L+'/tx.npz',A=A.astype('float32'),vw=vw.astype('float32'),V=V.astype('float32'),up=up,dn=dn,tr=tr)
print('saved',A.shape,f'{time.time()-t:.0f}')
