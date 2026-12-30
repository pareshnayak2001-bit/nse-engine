"""Fast copy of the live MID 10 / GROWTH 10 book machinery (stop_bt.simulate + r17 patches): next-close fills, 25% band,
weekly SuperTrend exit, regime exposure with gold, costs, Indian capital-gains tax each April, delisted sold at last price."""
import numpy as np
from numba import njit
@njit(cache=True,error_model='numpy')
def simulate(C, ST, sigrow, ranks, W, expo, GROW, dgap, aprl, fy, cost, cday, N, keep, band, start, useST, taxon, volw, maxpos_age):
    nD=C.shape[0]; M=64
    pj=np.full(M,-1); pu=np.zeros(M); pc=np.zeros(M); pe=np.zeros(M); pday=np.zeros(M); pl=np.zeros(M); ps=np.zeros(M,np.int64)
    nav=np.ones(nD); cash=1.0; st_cf=0.0; lt_cf=0.0; fst=0.0; flt=0.0
    pend=False; T=np.full(M,-1); TW=np.zeros(M); nT=0; pex=1.0; ntr=0; nwin=0; turn=0.0; sumw=0.0; suml=0.0
    def_=0
    for d in range(start,nD):
        if d>start and cash>0: cash*=GROW[d]
        cs=cost[d]
        if aprl[d]:
            y=fy[d]
            if y>=2024: sr,lr,ex=.20,.125,.125
            elif y>=2018: sr,lr,ex=.15,.10,.10
            elif y>=2004: sr,lr,ex=.15,0.,0.
            else: sr,lr,ex=.30,.10,0.
            # exemption is Rs 1-1.25 L; on a Rs 10 L start book = 0.1-0.125 of starting capital
            if taxon:
                st=fst+st_cf; lt=flt+lt_cf
                if st<0 and lt>0:
                    m=min(-st,lt); st+=m; lt-=m
                st_cf=min(st,0.); lt_cf=min(lt,0.)
                cash-=max(st,0.)*sr+max(lt-ex,0.)*lr
            fst=0.;flt=0.
        def_=0
        if pend:
            pend=False
            val=cash
            for i in range(M):
                if pj[i]>=0:
                    x=C[d,pj[i]]; val+=pu[i]*(x if x>0 else pl[i])
            for i in range(M):
                if pj[i]>=0:
                    f=False
                    for k in range(nT):
                        if T[k]==pj[i]: f=True;break
                    if pex<=0: f=False
                    if not f:
                        x=C[d,pj[i]]; x=x if x>0 else pl[i]
                        pr=pu[i]*x*(1-cs); cash+=pr; g=pr-pc[i]; turn+=pr/val
                        if cday[d]-pday[i]>365: flt+=g
                        else: fst+=g
                        ntr+=1; r=pr/pc[i]-1
                        if r>0: nwin+=1; sumw+=r
                        else: suml+=r
                        pj[i]=-1
            for k in range(nT):
                goal=val*pex*TW[k]; x=C[d,T[k]]
                if not x>0: continue
                for i in range(M):
                    if pj[i]==T[k]:
                        cur=pu[i]*x
                        if cur>goal*(1+band):
                            fr=(cur-goal)/cur; pr=pu[i]*fr*x*(1-cs); cb=pc[i]*fr; cash+=pr; g=pr-cb; turn+=pr/val
                            if cday[d]-pday[i]>365: flt+=g
                            else: fst+=g
                            pu[i]*=(1-fr); pc[i]-=cb
                        break
            for k in range(nT):
                goal=val*pex*TW[k]; x=C[d,T[k]]
                if not x>0: continue
                at=-1; fr_=-1
                for i in range(M):
                    if pj[i]==T[k]: at=i;break
                    if pj[i]<0 and fr_<0: fr_=i
                cur=pu[at]*x if at>=0 else 0.
                if goal>cur*(1+band) and goal>0:
                    amt=min(goal-cur,cash)
                    if amt>0:
                        cash-=amt; u=amt*(1-cs)/x
                        if at>=0: pu[at]+=u; pc[at]+=amt
                        elif fr_>=0:
                            pj[fr_]=T[k]; pu[fr_]=u; pc[fr_]=amt; pday[fr_]=cday[d]; pe[fr_]=x; pl[fr_]=x; ps[fr_]=0
        nv=cash
        for i in range(M):
            if pj[i]>=0:
                x=C[d,pj[i]]; sellit=False
                if x>0:
                    pl[i]=x; ps[i]=0
                    if useST and ST[d,pj[i]] and pday[i]<cday[d]: sellit=True
                else:
                    ps[i]+=1; x=pl[i]
                    if ps[i]>=10: sellit=True
                if sellit:
                    pr=pu[i]*x*(1-cs); cash+=pr; nv+=pr; g=pr-pc[i]
                    if cday[d]-pday[i]>365: flt+=g
                    else: fst+=g
                    ntr+=1; r=pr/pc[i]-1; turn+=pr/max(nav[d-1],1e-9)
                    if r>0: nwin+=1; sumw+=r
                    else: suml+=r
                    pj[i]=-1
                else: nv+=pu[i]*x
        nav[d]=nv
        s=sigrow[d]
        if s>=0:
            nT=0; R=ranks[s]; K=R.shape[0]
            for i in range(M):     # keep holdings still in the zone, best rank first
                pass
            for q in range(min(keep,K)):
                if R[q]<0 or nT>=N: break
                for i in range(M):
                    if pj[i]==R[q]: T[nT]=R[q]; TW[nT]=W[s,q]; nT+=1; break
            for q in range(K):
                if R[q]<0 or nT>=N: break
                f=False
                for k in range(nT):
                    if T[k]==R[q]: f=True;break
                if not f: T[nT]=R[q]; TW[nT]=W[s,q]; nT+=1
            if volw:
                t=0.
                for k in range(nT): t+=TW[k]
                for k in range(nT): TW[k]=TW[k]/t*(nT/N)
            else:
                for k in range(nT): TW[k]=1./N
            pend=True; pex=expo[d]
    return nav, ntr, nwin, turn, sumw, suml
