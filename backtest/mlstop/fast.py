"""Faster exits than Friday's close (PARESH, 1 Jan 2027, after TFCILTD and SBC). Versions fixed before any result was seen.
Line = the live weekly SuperTrend(10,3) line of the last finished week. A share locked at its lower limit can't be sold.
'next open' = seen after the close, sold at the next day's open. 'stop order' = sold in the day when the line is touched, at the line or the open if lower."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import fastsim; import run as r; from run import *; t0=time.time()
O,H,Lw=[P[k][:,ks] for k in 'OHL']; df=lambda a:pd.DataFrame(a,index=dates); Cf=df(C).ffill(limit=5); pc=Cf.shift(1).to_numpy(); C5=Cf.to_numpy()
with np.errstate(all='ignore'): ret=C/pc-1; lowf=Lw/pc-1
band=np.any([np.abs(-lowf-b)<.0035 for b in (.02,.05,.10,.20)],0)
LOCKC=(C<=Lw*1.0005)&band                                   # closed at the lower limit
LOCKD=(H<=Lw*1.002)&(ret<-.015)                             # one price all day, falling
# weekly SuperTrend line, as the live rule
wk=dates.to_period('W-FRI'); g=lambda a,f:getattr(df(a).ffill(limit=5).groupby(wk),f)().to_numpy(); wc,wh,wl=g(C,'last'),g(H,'max'),g(Lw,'min'); nW=len(wc)
wp=np.vstack([np.full((1,nS),np.nan),wc[:-1]]); tr=np.fmax(wh-wl,np.fmax(abs(wh-wp),abs(wl-wp))); atr=pd.DataFrame(tr).ewm(alpha=.1,adjust=False,min_periods=10).mean().to_numpy(); mid=(wh+wl)/2
fu=mid+3*atr; fl=mid-3*atr; up=np.ones((nW,nS),bool)
for w in range(1,nW):
    fu[w]=np.where(np.isnan(fu[w-1])|(fu[w]<fu[w-1])|(wc[w-1]>fu[w-1]),fu[w],fu[w-1]); fl[w]=np.where(np.isnan(fl[w-1])|(fl[w]>fl[w-1])|(wc[w-1]<fl[w-1]),fl[w],fl[w-1])
    u=np.where(up[w-1],~(wc[w]<fl[w]),wc[w]>fu[w]); up[w]=np.where(np.isnan(wc[w])|np.isnan(atr[w]),up[w-1],u)
wi=pd.factorize(wk)[0]; last=np.r_[wi[1:]!=wi[:-1],True]; chk=np.zeros((nD,nS),bool); chk[last]=~up[wi[last]]; print('weekly line same as live rule:',(chk[:-5]==ST[:-5]).mean())
LINE=np.full((nD,nS),np.nan); k=wi>0; LINE[k]=np.where(up[wi[k]-1],fl[wi[k]-1],np.nan)
below=np.nan_to_num(C,nan=1e18)<LINE; touch=np.nan_to_num(Lw,nan=1e18)<=LINE
late=lambda s:np.vstack([np.zeros((1,nS),bool),s[:-1]])
def drop(n,x):
    with np.errstate(all='ignore'): return (C5/Cf.shift(n).to_numpy()-1<=-x)&np.isfinite(C)
OC,OD=~LOCKC,~LOCKD; Of=np.where(O>0,O,C)
def same(s): return (s,C,OC)
def nxt(s,base=ST):   # fast signal -> next open; the live Friday exit stays at its own close
    q=late(s); return (q|base,np.where(q,Of,C),np.where(q,OD,OC))
fp=np.where(touch,np.fmin(Of,LINE),C)
V={'LIVE, paper book (sells even when locked)':(ST,C,np.ones_like(ST)),
 'LIVE, real life (waits while locked)':same(ST),
 'Line checked every day, sold next open':nxt(below),
 'Line checked every day, sold at that close':same(below|ST),
 'Stop order at the line':(touch|ST,fp,np.where(touch,OD,OC)),
 '8% fall in a day, next open':nxt(drop(1,.08)),'10% fall in a day, next open':nxt(drop(1,.10)),'15% fall in a day, next open':nxt(drop(1,.15)),
 '15% fall in 5 days, next open':nxt(drop(5,.15)),'20% fall in 5 days, next open':nxt(drop(5,.20)),'25% fall in 5 days, next open':nxt(drop(5,.25)),
 'Closed locked at lower limit, next open':nxt(LOCKC&(ret<-.045)),
 'Daily line or 10% day, next open':nxt(below|drop(1,.10)),
 'No exit between rebalances':same(np.zeros_like(ST))}
cur=[None]
def sm(C_,ST_,*a): return fastsim.simfast(cur[0][1],cur[0][2],C_,cur[0][0],*a)
r.simulate=sm
BAD=np.isin(syms.astype(str),['AURUM','SUVEN','GFLLIMITED','MIRZAINT','KESORAMIND','FEL','YESBANK'])
def score(u): m=uni(u); m[:,BAD]=False; return np.where(trend(m),live(m),np.nan)
if __name__=='__main__':
    R=topk(score('mid')); navs={}; rows=[]
    for k,v in V.items():
        cur[0]=v
        o={q:book(R,q) for q in (0,5,10,15)}; n=[(o[a][0]+o[b][0])/2 for a,b in((0,10),(5,15))]; a=pd.DataFrame([st1(x) for x in n]).mean().to_dict()
        y=(nD-START)/250; a.update(v=k,win=sum(x[2] for x in o.values())/sum(x[1] for x in o.values()),trades=sum(x[1] for x in o.values())/4/y); rows.append(a); navs[k]=np.mean(n,0); print(k,f"{100*a['cagr']:.1f}",f'{time.time()-t0:.0f}s',flush=True)
    out=[table(rows)]; M=pd.DataFrame(navs,index=dates)[START:].resample('ME').last().apply(np.log).diff().dropna(); rng=np.random.default_rng(0); n=len(M); b0='LIVE, real life (waits while locked)'
    Y=pd.DataFrame(navs,index=dates)[START:].resample('YE').last().pct_change().dropna()
    for k in V:
        if k==b0: continue
        d=(M[k]-M[b0]).to_numpy(); b=[d[(rng.integers(0,n,n//12+1)[:,None]+np.arange(12)).ravel()[:n]%n].mean()*12 for _ in range(3000)]
        out.append(f'- {k}: {100*d.mean()*12:+.1f} log pts/yr vs LIVE real life, 90% range {100*np.quantile(b,.05):+.1f} to {100*np.quantile(b,.95):+.1f}; ahead in {int((Y[k]>Y[b0]).sum())} of {len(Y)} years')
    # what happened to real MID 10 holdings after each trigger
    ev_={'closed under the line midweek':below&~last[:,None],'fell 10%+ in a day':drop(1,.10),'fell 20%+ in 5 days':drop(5,.20),'closed locked at the lower limit':LOCKC&(ret<-.045)}
    out+=['','| Trigger on a MID 10 holding | times a year | locked that close | next open vs that close | that week\'s last close vs next open | 5 days after next open | 21 days after next open | share higher after 21 days |','|---|---|---|---|---|---|---|---|']
    Cl=df(C).ffill(limit=30).to_numpy(); lastix=np.array([np.nonzero(wi==w)[0][-1] for w in range(wi[-1]+1)])
    for k,s in ev_.items():
        seen=set(); A=[]
        for o in SIG:
            gg=[d for d in SIG[o] if d>=START and ix[d]>=0]; held=[]
            for u,d in enumerate(gg[:-1]):
                z=[j for j in R[ix[d]][:20] if j>=0]; held=[j for j in held if j in z]; held=(held+[j for j in R[ix[d]] if j>=0 and j not in held])[:10]
                for j in held:
                    for q in range(d+2,gg[u+1]+1):
                        if s[q,j]:
                            if (q,j) not in seen and q+23<nD and K['expo'][q]>0:
                                op=Of[q+1,j]; seen.add((q,j))
                                if op>0: A.append((LOCKC[q,j],op/Cl[q,j]-1,Cl[lastix[wi[q]],j]/op-1 if lastix[wi[q]]>q else np.nan,Cl[q+6,j]/op-1,Cl[q+22,j]/op-1))
                            break
        A=np.array(A,float); out.append(f'| {k} | {len(A)/((nD-START)/250):.1f} (any start day) | {100*A[:,0].mean():.0f}% | {100*np.nanmean(A[:,1]):+.1f}% | {100*np.nanmean(A[:,2]):+.1f}% | {100*np.nanmean(A[:,3]):+.1f}% | {100*np.nanmean(A[:,4]):+.1f}% (median {100*np.nanmedian(A[:,4]):+.1f}%) | {100*np.nanmean(A[:,4]>0):.0f}% |')
    s='\n'.join(out); print(s); open('results/fast_mid.md','w').write(s+'\n')
