"""How often each exit really sells a MID 10 holding, how late, and what the sold stock did next. Reference book = monthly list, no exit."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from run import *; import mlstop
Z=np.load(LAB+'/exits.npz'); V={n:np.unpackbits(Z[f'v{i}'])[:nD*nS].reshape(nD,nS).astype(bool) for i,n in enumerate(Z['names'])}
m=uni('mid'); R=topk(np.where(trend(m),live(m),np.nan)); C5=pd.DataFrame(C).ffill(limit=10).to_numpy(); out=['| Exit | holdings sold by it between rebalances, a year | fall from the peak since buying when sold (median) | next 21 days (average) | all holdings, next 21 days |','|---|---|---|---|---|']
for k in list(V):
    if k.startswith('No exit'): continue
    s=V[k]; n=0; f=[]; a=[]; base=[]
    for o in SIG:
        g=[d for d in SIG[o] if d>=START and ix[d]>=0]; held=[]; pk={}
        for u,d in enumerate(g[:-1]):
            z=[j for j in R[ix[d]][:20] if j>=0]; held=[j for j in held if j in z]; held=(held+[j for j in R[ix[d]] if j>=0 and j not in held])[:10]; pk={j:pk.get(j,0) for j in held}
            for j in list(held):
                if d+22<nD: base.append(C5[min(d+22,nD-1),j]/C5[d+1,j]-1)
                for q in range(d+2,g[u+1]+1):
                    pk[j]=max(pk[j],np.nan_to_num(C5[q,j]))
                    if s[q,j]: n+=1; f.append(C5[q,j]/pk[j]-1); held.remove(j); q+21<nD and a.append(C5[q+21,j]/C5[q,j]-1); break
    out.append(f'| {k} | {n/4/((nD-START)/250):.1f} | {100*np.nanmedian(f):.0f}% | {100*np.nanmean(a):+.1f}% | {100*np.nanmean(base):+.1f}% |')
s='\n'.join(out); print(s); open('results/fires.md','w').write(s+'\n')
