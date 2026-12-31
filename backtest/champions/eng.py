"""Trade-by-trade account: buy-stops, protective stops, part sales, adding to winners, exposure steps, borrowed money with interest, costs, Indian tax."""
import numpy as np
from numba import njit
M=48
@njit(cache=True)
def run(A,C,O,H,Lo,T1,T2,adr,e10,ptr,cj,ct,cs,cr,mode,mktok,i0,i1,yr,mon,cday,cost,
        risk,wcap,maxp,gross,ladder,partR,partF,be,exh,addR,nadd,tstop,prog,intr,tax,softday,maxgap,tr):
    """cj/ct/cs/cr = candidate stock, trigger, stop, score, sorted by day with ptr. mode 0 buy-stop, 1 next open.
    ladder: slot weights (Kell), empty = size by risk. prog: 0 fixed, 1 risk x1/.5/.25 by the last 10 closed trades. tr: trade log array."""
    pj=np.full(M,-1); q=np.zeros(M); en=np.zeros(M); cb=np.zeros(M); st=np.zeros(M); r0=np.zeros(M); da=np.zeros(M); la=np.zeros(M); sl=np.zeros(M,np.int64); pt=np.zeros(M,np.int64); ad=np.zeros(M,np.int64); stale=np.zeros(M); real=np.zeros(M); q0=np.zeros(M); di=np.zeros(M,np.int64)
    cash=1.0; nav=np.ones(i1); nt=0; stg=0.; ltg=0.; cst=0.; clt=0.; last=np.zeros(10); nl=0; gsum=0.; minv=0.
    L_=len(ladder); dead=False
    for d in range(i0,i1):
        if d>i0 and cash<0: cash*=(1+intr)**((cday[d]-cday[d-1])/365.)
        if d>i0 and cash>0: cash*=1.03**((cday[d]-cday[d-1])/365.)      # idle cash earns 3%
        if tax and d>i0 and mon[d]==4 and mon[d-1]==3:
            y=yr[d]-1; a,b,ex=(.20,.125,.125) if y>=2024 else ((.15,.10,.10) if y>=2018 else (.15,0.,0.))
            s_=stg+cst; l_=ltg+clt
            if s_<0 and l_>0:
                m=min(-s_,l_); s_+=m; l_-=m
            cst=min(s_,0.); clt=min(l_,0.); cash-=max(s_,0.)*a+max(l_-ex,0.)*b; stg=0.; ltg=0.
        k=cost[d]; eq=cash
        for i in range(M):
            if pj[i]>=0: eq+=q[i]*la[i]
        if eq<=0.02: dead=True
        # ---- open positions
        for i in range(M):
            j=pj[i]
            if j<0: continue
            if np.isnan(A[d,j]):
                stale[i]+=1; x=la[i] if (stale[i]>=10 or dead) else -1.
                f=1.
            else:
                stale[i]=0; da[i]+=1; o,h,l,c=O[d,j],H[d,j],Lo[d,j],C[d,j]; x=-1.; f=1.
                if o<=st[i]: x=o
                elif l<=st[i]: x=st[i]
                elif dead: x=c
                else:
                    if partF>0 and pt[i]==0 and h>=en[i]+partR*r0[i]:
                        px=max(o,en[i]+partR*r0[i]); s=q[i]*partF; pr=s*px*(1-k); b_=cb[i]*partF; cash+=pr; stg+=pr-b_; real[i]+=pr-b_; q[i]-=s; cb[i]-=b_; pt[i]=1
                        if be: st[i]=max(st[i],en[i])
                    if exh>0 and pt[i]<2 and c>e10[d,j]*(1+exh*adr[d,j]):
                        s=q[i]*.5; pr=s*c*(1-k); b_=cb[i]*.5; cash+=pr; stg+=pr-b_; real[i]+=pr-b_; q[i]-=s; cb[i]-=b_; pt[i]=2
                    if ad[i]<nadd and h>=en[i]+(ad[i]+1)*addR*r0[i]:
                        px=max(o,en[i]+(ad[i]+1)*addR*r0[i]); s=q0[i]*(.6 if ad[i]==0 else .4); am=s*px
                        if am<eq*gross-(eq-cash) and am>0:
                            cash-=am*(1+k); q[i]+=s; cb[i]+=am*(1+k); ad[i]+=1; st[i]=max(st[i],px-r0[i])
                    if da[i]>=2 and c<T1[d,j] and c<T2[d,j]: x=c
                    elif tstop>0 and da[i]==tstop and c<en[i]: x=c
                    la[i]=c
            if x>0:
                pr=q[i]*x*(1-k); g=pr-cb[i]; cash+=pr
                if cday[d]-cday[di[i]]>365: ltg+=g
                else: stg+=g
                R=(real[i]+g)/(q0[i]*r0[i])
                if nt<len(tr): tr[nt,0]=di[i]; tr[nt,1]=d; tr[nt,2]=j; tr[nt,3]=R; tr[nt,4]=x/en[i]-1; tr[nt,5]=(real[i]+g)/eq
                nt+=1; last[nl%10]=R; nl+=1; pj[i]=-1
        eq=cash; inv=0.; np_=0
        for i in range(M):
            if pj[i]>=0: inv+=q[i]*la[i]; np_+=1
        eq+=inv
        # ---- new buys from yesterday's list
        if d>i0 and not dead and mktok[d-1]:
            mul=1.
            if prog and nl>=5:
                z=last[:min(nl,10)].sum(); mul=1. if z>0 else (.5 if z>-4 else .25)
            for c_ in range(ptr[d-1],ptr[d]):
                if np_>=maxp or inv>=eq*gross*mul*.98: break
                j=cj[c_]; tg=ct[c_]; s0=cs[c_]
                if np.isnan(A[d,j]): continue
                own=False
                for i in range(M):
                    if pj[i]==j: own=True;break
                if own: continue
                o=O[d,j]
                if mode==1: px=o; ref=tg
                else:
                    if H[d,j]<tg: continue
                    px=max(tg,o); ref=tg
                if px>ref*(1+maxgap) or px<=s0: continue
                r=px-s0; sk=-1
                if r<.01*px: continue
                if L_>0:
                    for z in range(L_):
                        u=False
                        for i in range(M):
                            if pj[i]>=0 and sl[i]==z: u=True;break
                        if not u: sk=z;break
                    if sk<0: break
                    val=eq*ladder[sk]*gross*mul
                else: val=min(eq*risk*mul/(r/px),eq*wcap)
                val=min(val,eq*gross*mul-inv)
                if val<eq*.01: continue
                n=val/px; cash-=val*(1+k)
                hit=Lo[d,j]<=s0 if (not softday or px==o) else C[d,j]<=s0
                if hit:
                    pr=n*s0*(1-k); cash+=pr; g=pr-val*(1+k); stg+=g; R=g/(n*r)
                    if nt<len(tr): tr[nt,0]=d; tr[nt,1]=d; tr[nt,2]=j; tr[nt,3]=R; tr[nt,4]=s0/px-1; tr[nt,5]=g/eq
                    nt+=1; last[nl%10]=R; nl+=1; continue
                for i in range(M):
                    if pj[i]<0: break
                pj[i]=j; q[i]=n; q0[i]=n; en[i]=px; cb[i]=val*(1+k); st[i]=s0; r0[i]=r; da[i]=0; la[i]=C[d,j]; sl[i]=sk; pt[i]=0; ad[i]=0; stale[i]=0; real[i]=0; di[i]=d; inv+=n*C[d,j]; np_+=1
        v=cash; inv=0.
        for i in range(M):
            if pj[i]>=0: v+=q[i]*la[i]; inv+=q[i]*la[i]
        nav[d]=max(v,1e-6); gsum+=inv/max(v,1e-6)
    if tax:
        s_=stg+cst+ltg+clt
        for i in range(M):
            if pj[i]>=0: s_+=q[i]*la[i]*(1-cost[i1-1])-cb[i]
        nav[i1-1]-=max(s_,0.)*.2
    return nav,nt,gsum/(i1-i0)
