"""Extra, not in RULES.md: less money in the smaller shares instead of a stricter exit; what shares did after a strict exit; how far the live line sits."""
import os; os.environ.pop('MORE',None)
from step1 import *; import sys; sys.path.insert(0,H0+'/../micro'); import growth as gr; S7=S17
def go(R,k,start,small=1.):
    c_=SZ[sd]; W=np.where(np.take_along_axis(c_,np.maximum(R,0),1)==1,small,1.); sr=-np.ones(nD,np.int64); s_=SIG(k); s_=s_[ix[s_]>=0]; sr[s_]=ix[s_]; f=np.nonzero(np.diff(E)!=0)[0]+1; f=f[ix[f]>=0]; sr[f]=ix[f]; z=lambda v,t=np.int64:np.array([v,v],t)
    return simulate(C,ST,sr,R,W,E,GROW,K['dgap'],aprl,yr-1,cost,cday,10,20,.25,start,True,True,small<1,0,XC,SZ,WM,DM,z(1),z(0),z(0.,float),z(1),z(0.,float),FR,OP,LK)[0]*SW/SW[start]
def cap(R,n):                                              # smaller shares past the n-th best are left out
    c_=np.where(R>=0,np.take_along_axis(SZ[sd],np.maximum(R,0),1),0); keep=(R>=0)&((c_==0)|(np.cumsum(c_,1)<=n)); O=-np.ones_like(R)
    for i in range(len(R)): v=R[i][keep[i]]; O[i,:len(v)]=v
    return O
G=gr.growers(topk(score(101,500,50),50)); g={q:go(G,q,S7) for q in OFF}; A=('2017-01-01','2027-01-02'); rows=[]
for h,p in((250,50),(300,50),(400,20)):
    R=topk(score(101,h,p))
    for nm,r_,w in(('full size',R,1.),('smaller at half size',R,.5),('at most 3 smaller',cap(R,3),1.),('at most 2 smaller',cap(R,2),1.)):
        if h==250 and nm!='full size': continue
        b={q:go(r_,q,S00,w) for q in OFF}; b7={q:go(r_,q,S7,w) for q in OFF}; x=[gr.mix([(b7[a]+b7[c])/2,g[z]],(.5,.5),S7) for (a,c),z in((MP[0],0),(MP[1],5),(MP[0],10),(MP[1],15))]; m=lambda f,n,a,c,s:np.mean([f(y,a,c,s) for y in n.values()] if isinstance(n,dict) else [f(y,a,c,s) for y in n])
        rows.append([f'MID 10 to {h}, Rs {p}: {nm}',m(cg,b,'2000-01-01','2027-01-02',S00),m(cg,b,'2000-01-01','2013-01-01',S00),m(cg,b,'2013-01-01','2027-01-02',S00),m(dd,b,'2000-01-01','2027-01-02',S00),m(dd,b,'2013-01-01','2027-01-02',S00),m(cg,x,*A,S7),m(cg,x,'2017-01-01','2021-01-01',S7),m(cg,x,'2021-01-01','2027-01-02',S7),m(dd,x,*A,S7)])
print(pd.DataFrame(rows,columns='version,MID a year,2000-12,2013-26,worst fall,fall since 2013,split a year,split 2017-20,split 2021-26,split worst fall'.split(',')).round(1).to_string(index=False))
# after a 15% trailing fall from the 3-month high: did the share go on falling?
hi=Cf.rolling(63,min_periods=40).max().to_numpy(); c=Cf.to_numpy(); dn=(c<hi*.85); first=dn&~np.vstack([np.zeros((1,nS),bool),dn[:-1]]); top=np.zeros((nD,nS),bool); R=topk(score(101,500,50),50)
for i,d in enumerate(sd):
    j=R[i]; j=j[j>=0]; top[d:min(d+45,nD),j]=True
def aft(cls,n):
    d,j=np.nonzero(first&top&(SZ==cls)); k=(d+1+n<nD)&(yr[d]>=2013); d,j=d[k],j[k]; q=c[d+1+n,j]/c[d+1,j]-1; q=q[np.isfinite(q)]; return f'{len(q)} cases, average {100*q.mean():+.1f}%, higher {100*(q>0).mean():.0f}%, fell another 15%+ {100*(q<-.15).mean():.0f}%, rose 15%+ {100*(q>.15).mean():.0f}%'
for nm,cl in(('mid',0),('smaller',1)):
    for n in(21,63): print(f'{nm}: after closing 15% under the 3-month high, next {n} sessions:',aft(cl,n))
# distance to the live line
u=strend.__code__
def line(m=3.):
    p=np.vstack([np.full((1,nS),np.nan),wc[:-1]]); t=np.fmax(wh-wl,np.fmax(abs(wh-p),abs(wl-p))); a=pd.DataFrame(t).ewm(alpha=.1,adjust=False,min_periods=10).mean().to_numpy(); f=(wh+wl)/2-m*a
    for w in range(1,len(wc)): f[w]=np.where(np.isnan(f[w-1])|(f[w]>f[w-1])|(wc[w-1]<f[w-1]),f[w],f[w-1])
    return f
Lf_=line(); wi=np.searchsorted(last,np.arange(nD)); wi=np.minimum(wi,len(last)-1)
for nm,cl in(('mid',0),('smaller',1)):
    z=[]
    for i,d in enumerate(sd):
        if yr[d]<2013: continue
        j=R[i][:20]; j=j[j>=0]; j=j[SZ[d,j]==cl]; z+=list(1-Lf_[wi[d]-1,j]/c[d,j])
    z=np.array(z); z=z[np.isfinite(z)]; print(nm,f'fall needed to reach the live line: middle {100*np.median(z):.0f}%, n {len(z)}')
