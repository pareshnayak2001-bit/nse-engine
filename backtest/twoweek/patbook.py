"""Part C2: each turning-point pattern as a 10-share book. Buy next open, 10 slots, strongest live-momentum share first when there are too many signals.
Exit A: after 10 sessions. Exit B: sold at the next open after a close under the turning low, or (once 10 sessions old) under the 20-day average; at most 63 sessions.
0.3% a side (0.5% before 2013), 15%/20% tax on each year's net gain, losses carried forward, idle cash 6% a year."""
from base import *
from numba import njit
Z=load(); F,Cf,Hf,Lf,Of=feats(Z); D,el,yr=Z['D'],Z['el'],Z['yr']; n,m=Cf.shape; a0=int(np.searchsorted(D.values,np.datetime64('2005-01-01'))); f,lock=fwd(Z,Cf,Of)
z=np.load(LAB+'/sig.npz',allow_pickle=True); SG={k:np.unpackbits(z[f'p{i}'])[:n*m].reshape(n,m).astype(bool) for i,k in enumerate(z['names'])}
cl=pd.DataFrame(Z['C']).ffill().to_numpy(); tr=np.isfinite(Z['C']); mom=np.nan_to_num(F['mom'],nan=-9).astype(float); low=pd.DataFrame(Lf).rolling(10,min_periods=5).min().to_numpy(); ma20=F['ma20'].astype(float); cost=np.where(yr>=2013,.003,.005); ap=np.r_[False,(D.month[1:]==4)&(D.month[:-1]==3)]; tax=np.where(yr>=2024,.2,.15)
@njit
def run(S,Of,cl,tr,mom,low,ma20,cost,ap,tax,a0,B,seed):
    n,m=S.shape; J=np.full(10,-1); U=np.zeros(10); P=np.zeros(10); E=np.zeros(10,np.int64); SL=np.zeros(10); X=np.zeros(10,np.bool_); cash=1.; nav=np.ones(n); g=0.; nt=0; w=0
    for d in range(a0,n):
        cash*=1.06**(1/250)
        if ap[d]:
            if g>0: cash-=g*tax[d]; g=0.
        v=cash
        for i in range(10):
            if J[i]>=0: v+=U[i]*cl[d-1,J[i]]
        for i in range(10):
            if J[i]>=0 and X[i] and (tr[d,J[i]] or d-E[i]>90):
                p=Of[d,J[i]] if tr[d,J[i]] else cl[d,J[i]]; q=U[i]*p*(1-cost[d]); cash+=q; g+=q-P[i]; nt+=1; w+=q>P[i]; J[i]=-1; X[i]=False
        c=np.nonzero(S[d-1])[0]; c=c[np.argsort(-mom[d-1][c])]; k=0
        for i in range(10):
            if J[i]>=0: continue
            while k<len(c):
                j=c[k]; k+=1; h=False
                for q_ in range(10):
                    if J[q_]==j: h=True
                if h or not tr[d,j]: continue
                a=min(v/10,cash)
                if a<=v*.01: break
                J[i]=j; U[i]=a*(1-cost[d])/Of[d,j]; P[i]=a; cash-=a; E[i]=d; SL[i]=low[d-1,j]; X[i]=False; break
        v=cash
        for i in range(10):
            j=J[i]
            if j<0: continue
            v+=U[i]*cl[d,j]; age=d-E[i]
            if B==0: X[i]=X[i] or age>=9
            else: X[i]=X[i] or cl[d,j]<SL[i] or (age>=10 and ma20[d,j]<0) or age>=63
            if not tr[d,j] and age>20 and not tr[max(0,d-10):d+1,j].any(): X[i]=True; E[i]=-99
        nav[d]=v
    return nav,nt,w
day=D.values.astype('datetime64[D]').astype(int); iB=int(np.searchsorted(D.values,np.datetime64('2016-01-01')))-1; cg=lambda v,a,b:100*((v[b]/v[a])**(365.25/(day[b]-day[a]))-1); nav0=lambda v:v[a0:]/np.maximum.accumulate(v[a0:])-1
R=[]
for k,s in SG.items():
    for B in(0,1):
        v,nt,w=run(s&~lock,Of,cl,tr,mom,low,ma20,cost,ap,tax,a0,B,0); R.append(dict(pattern=k,exit='10 sessions' if B==0 else 'stop + run',all=cg(v,a0-1,n-1),h1=cg(v,a0-1,iB),h2=cg(v,iB,n-1),fall=100*nav0(v).min(),trades=nt/((n-a0)/250),win=100*w/nt))
T=pd.DataFrame(R).sort_values('h1',ascending=False); T.to_csv('results/patbook.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
