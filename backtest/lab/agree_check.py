"""Robustness of Part A's passes: all 20 start days, costs doubled, filled a day late, without 2020. Needs LAB_DIR with feats made by feats.py on range(20) start days."""
import run
from agree_lab import *
if __name__=='__main__':
    t=time.time(); R=np.zeros((len(sd),nS))
    for a,c,p in Parallel(4,backend='multiprocessing')(delayed(job)(y,s) for y in range(Y0,2027) for s in range(5)): R[a,c]+=pd.Series(p).groupby(a).rank(pct=True).to_numpy()/5
    print('model',time.time()-t,flush=True)
    for k in range(20): SIG[k]=np.array(mk.groupby([dates.year,dates.month]).nth(k).values,int)
    st=int(np.searchsorted(dates.values,np.datetime64(f'{Y0}-01-01'))); lM,lm,V_=live(M),live(m),F['vwap']
    V={'MID 10':on(lm,TM),'A1':combine([lM,V_,R],TL),'A2':combine([lM,V_,R],TL,2),'A4':combine([lm,V_,R],TM),'momentum 101-500':on(lM,TL),'momentum + holders':combine([lM,V_],TL)}
    V={n:topk(s) for n,s in V.items()}; C0=run.C; sg=lambda z,A,B:(lambda i,j:(z[j]/z[i])**(365.25/(cday[j]-cday[i]))-1)(max(np.searchsorted(dates.values,np.datetime64(A))-1,st),np.searchsorted(dates.values,np.datetime64(B))-1)
    for lab,cm,late in(('base',1,0),('costs x2',2,0),('one day late',1,1)):
        run.C=np.vstack([C0[1:],C0[-1:]]) if late else C0; res={}
        for n,T in V.items():
            o=[run.book(T,k,start=st,cm=cm)[0] for k in range(20)]; q=[]
            for k in range(10):
                z=(o[k]+o[k+10])/2; z[:st]=1; w=z[st-1:]; a19,a20=sg(z,'2006-01-01','2020-01-01'),sg(z,'2021-01-01','2027-01-01')
                q.append([sg(z,'2006-01-01','2027-01-01'),sg(z,'2006-01-01','2016-07-01'),sg(z,'2016-07-01','2027-01-01'),np.exp((14*np.log1p(a19)+6*np.log1p(a20))/20)-1,sg(z,'2022-01-01','2027-01-01'),(w/np.maximum.accumulate(w)-1).min()])
            res[n]=np.array(q)*100
        print('\n'+lab+'\n| version | all | lowest-highest | half 1 | half 2 | without 2020 | 2022-26 | worst fall | pairs ahead: all / half 1 / half 2 / both |'); b=res['MID 10']
        for n,q in res.items(): x=q[:,:3]>b[:,:3]; print(f'| {n} | {q[:,0].mean():.1f} | {q[:,0].min():.1f}-{q[:,0].max():.1f} | '+' | '.join(f'{v:.1f}' for v in q[:,1:].mean(0))+f' | {x[:,0].sum()} / {x[:,1].sum()} / {x[:,2].sum()} / {(x[:,1]&x[:,2]).sum()} |',flush=True)
    print(time.time()-t,'PIPE_END')
