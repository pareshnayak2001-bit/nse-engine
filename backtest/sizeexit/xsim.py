"""../micro/mksim.py's simulator with one exit per category of share (category fixed when the share is bought)."""
import os,sys; H0=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H0+'/../micro')
from check import *; import mksim
s=mksim.s
def rep(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
rep('maxpos_age, XC):','maxpos_age, XC, CLS, WM, DM, wi, di, TR, TF, SL, FR, OP, LK):')
rep('ps=np.zeros(M,np.int64)','ps=np.zeros(M,np.int64); pk=np.zeros(M); kl=np.zeros(M,np.int64); xf=np.zeros(M,np.int64); nx=0')
rep('pl[fr_]=x; ps[fr_]=0','pl[fr_]=x; ps[fr_]=0; pk[fr_]=x; kl[fr_]=CLS[d,T[k]]; xf[fr_]=0')
rep('if useST and ST[d,pj[i]] and pday[i]<cday[d]: sellit=True','''pk[i]=max(pk[i],x)
                    if pday[i]<cday[d]:
                        q_=kl[i]; j_=pj[i]
                        if xf[i]==1:
                            if not LK[d,j_]:
                                sellit=True; nx+=1
                                if OP[d,j_]>0: x=OP[d,j_]
                        elif WM[wi[q_],d,j_] or (TR[q_]>0 and TF[q_]==1 and FR[d] and x<pk[i]*(1-TR[q_])): sellit=True; nx+=1
                        elif DM[di[q_],d,j_] or (TR[q_]>0 and TF[q_]==0 and x<pk[i]*(1-TR[q_])) or (SL[q_]>0 and x<pe[i]*(1-SL[q_])): xf[i]=1''')
rep('return nav, ntr, nwin, turn, sumw, suml','return nav, ntr, nwin, nx')
exec(compile(s.replace('cache=True,',''),'xsim','exec'))
_=np.load(LAB+'/panel.npz',allow_pickle=True); js=np.searchsorted(_['syms'].astype(str),syms); H,Lw,OP=[_[k][:,js] for k in('H','L','O')]
ffl=lambda a:pd.DataFrame(a,index=dates).ffill(limit=5); Cf,Hf,Lf=ffl(C),ffl(H),ffl(Lw); prev=Cf.shift(1).to_numpy()
LK=(H<=Lw*1.0001)&(C<prev)
wk=dates.to_period('W-FRI'); last=pd.Series(range(nD),index=dates).groupby(wk).max().to_numpy(); FR=np.zeros(nD,bool); FR[last]=True
def strend(h,l,c,n,m):
    p=np.vstack([np.full((1,c.shape[1]),np.nan),c[:-1]]); t=np.fmax(h-l,np.fmax(abs(h-p),abs(l-p))); a=pd.DataFrame(t).ewm(alpha=1/n,adjust=False,min_periods=n).mean().to_numpy(); u=(h+l)/2+m*a; f=(h+l)/2-m*a; s_=np.ones(c.shape,bool)
    for w in range(1,len(c)):
        u[w]=np.where(np.isnan(u[w-1])|(u[w]<u[w-1])|(c[w-1]>u[w-1]),u[w],u[w-1]); f[w]=np.where(np.isnan(f[w-1])|(f[w]>f[w-1])|(c[w-1]<f[w-1]),f[w],f[w-1]); s_[w]=np.where(np.isnan(c[w])|np.isnan(a[w]),s_[w-1],np.where(s_[w-1],~(c[w]<f[w]),c[w]>u[w]))
    return ~s_
wc,wh,wl=Cf.groupby(wk).last().to_numpy(),Hf.groupby(wk).max().to_numpy(),Lf.groupby(wk).min().to_numpy()
def weekly(m): o=np.zeros((nD,nS),bool); o[last]=strend(wh,wl,wc,10,m); return o
ma50=Cf.rolling(50,min_periods=45).mean().to_numpy(); u50=np.zeros((nD,nS),bool); u50[last]=(C<ma50)[last]
Z0=np.zeros((nD,nS),bool); WM=np.stack([Z0,ST,weekly(4),weekly(2),weekly(1.5),u50]); DM=np.stack([Z0,strend(Hf.to_numpy(),Lf.to_numpy(),Cf.to_numpy(),10,3)&np.isfinite(C),C<prev*.9,C<prev*.92,C<prev*.88])
# name: (weekly signal, daily signal, trailing stop, trailing on Fridays only, loss stop)
X={'live line (weekly SuperTrend 10,3)':(1,0,0,1,0),'looser line 10,4':(2,0,0,1,0),'tighter line 10,2':(3,0,0,1,0),'tightest line 10,1.5':(4,0,0,1,0),'trailing 20%, Fridays':(0,0,.2,1,0),'trailing 15%, Fridays':(0,0,.15,1,0),'trailing 15%, every day':(0,0,.15,0,0),'trailing 10%, every day':(0,0,.10,0,0),'live line + 10% loss stop':(1,0,0,1,.10),'under 50-day average, Fridays':(5,0,0,1,0),'daily SuperTrend 10,3':(0,1,0,1,0),'live line + 10% one-day fall':(1,2,0,1,0),'no exit between rebalances':(0,0,0,1,0)}
X2={'live line + 8% one-day fall':(1,3,0,1,0),'live line + 12% one-day fall':(1,4,0,1,0)}                 # neighbours, added after step 1
X|=X2 if os.environ.get('MORE') else {}
LV='live line (weekly SuperTrend 10,3)'
SZ=(RK[0][row]>250).astype('int8')
def swing(lo,hi,pm=50):
    v=np.where(np.isfinite(score(lo,hi,pm)),F['vol'],np.nan); return (F['vol']>np.nanmedian(v,1)[:,None])[row].astype('int8')
CNT=[0,0,0]
def run(R,k,start,a=LV,b=None,cls=SZ,N=10,full=False):
    b=b or a; A,B=X[a],X[b]; z=lambda i,t=float:np.array([A[i],B[i]],t)
    sr=-np.ones(nD,np.int64); s_=SIG(k); s_=s_[ix[s_]>=0]; sr[s_]=ix[s_]; f=np.nonzero(np.diff(E)!=0)[0]+1; f=f[ix[f]>=0]; sr[f]=ix[f]
    o=simulate(C,ST,sr,R,np.ones(R.shape),E,GROW,K['dgap'],aprl,yr-1,cost,cday,N,2*N,.25,start,True,True,False,0,XC,cls,WM,DM,z(0,np.int64),z(1,np.int64),z(2),z(3,np.int64),z(4),FR,OP,LK); n=o[0]*SW/SW[start]; return (n,o[1],o[2],o[3]) if full else n
