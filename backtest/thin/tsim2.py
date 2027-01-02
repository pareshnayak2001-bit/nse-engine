import numpy as np
from numba import njit
@njit(cache=True,error_model='numpy')
def sim(vw,V,up,dn,lastday,hs,cday,aprl,sig,T,N,K,part,fee,start,tax,hair,cashr,buydays,exact,expo,grow):
    """T[s]: target columns (-1 padded) for signal s; sig[d]=s on the signal day (orders from next day). K = book size in rupees, held constant:
    a day's fill is capped at part*traded value/K of the book. hs = half spread per signal month/stock. exact=True ignores caps, locks, spread."""
    nD,nS=vw.shape;u=np.zeros(nS);cb=np.zeros(nS);bd=np.zeros(nS);lp=np.zeros(nS);goal=np.full(nS,-1.);inT=np.zeros(nS,np.bool_)
    held=np.zeros(nS,np.bool_);cash=1.;nav=np.ones(nD);st=lt=0.;cst=clt=0.;s0=-1;age=10**6;cs=0;want=0.;got=0.;turn=0.;inv=0.;costs=0.;sells=0;sdays=0.;wins=0;ntr=0;od=np.zeros(nS);yrs=0
    for d in range(start,nD):
        if d>start:cash*=grow[d]
        if aprl[d]:
            y=cday[d]/365.25+1970
            if y>=2024.5:sr,lr=.20,.125
            elif y>=2018.3:sr,lr=.15,.10
            else:sr,lr=.15,0.
            a=st+cst;b=lt+clt
            if a<0 and b>0:
                m=min(-a,b);a+=m;b-=m
            cst=min(a,0.);clt=min(b,0.);st=0.;lt=0.
            if tax:cash-=max(a,0.)*sr+max(b,0.)*lr
        if sig[d-1]>=0:
            s0=sig[d-1];age=0;inT[:]=False;n=0
            for q in range(T.shape[1]):
                if T[s0,q]>=0:inT[T[s0,q]]=True;n+=1
            for j in range(nS):
                if held[j] and not inT[j]:goal[j]=0.;od[j]=cday[d]
                elif inT[j]:goal[j]=nav[d-1]/N*expo[d-1]
                else:goal[j]=-1.
            for j in range(nS):
                if inT[j] and goal[j]>0:want+=max(0.,1-(u[j]*lp[j])/goal[j]) if goal[j]>0 else 0
        for j in range(nS):                       # sells first
            if not held[j]:continue
            if d>lastday[j]+60:                     # gone from both exchanges
                p=lp[j]*(1-hair)*u[j];cash+=p;g=p-cb[j]
                if cday[d]-bd[j]>365:lt+=g
                else:st+=g
                ntr+=1;wins+=g>0;u[j]=0;cb[j]=0;held[j]=False;goal[j]=-1.;continue
            x=vw[d,j]
            if not x>0:continue
            if goal[j]>=0:
                cur=u[j]*x
                if goal[j]==0. or cur>goal[j]*1.25:
                    if (not exact) and dn[d,j]:continue
                    q=cur-goal[j]
                    if not exact:q=min(q,part*V[d,j]/K*nav[d-1])
                    if q<=0:continue
                    c=fee+(0. if exact else hs[s0,j]);fr=min(1.,q/cur);pr=q*(1-c);g=pr-cb[j]*fr;cash+=pr;turn+=q/nav[d-1];costs+=q*c/nav[d-1]
                    if cday[d]-bd[j]>365:lt+=g
                    else:st+=g
                    if goal[j]==0. and fr>=.9999:
                        ntr+=1;wins+=g>0;sells+=1;sdays+=cday[d]-od[j];u[j]=0;cb[j]=0;held[j]=False;goal[j]=-1.
                    else:u[j]*=1-fr;cb[j]*=1-fr
        age+=1
        if age<=buydays:
            for q0 in range(T.shape[1]):
                j=T[s0,q0]
                if j<0:continue
                x=vw[d,j]
                if not x>0 or goal[j]<=0:continue
                if (not exact) and up[d,j]:continue
                q=goal[j]-u[j]*x
                if held[j] and q<goal[j]*.02:continue
                q=min(q,cash)
                if not exact:q=min(q,part*V[d,j]/K*nav[d-1])
                if q<=1e-9:continue
                c=fee+(0. if exact else hs[s0,j])
                if not held[j]:bd[j]=cday[d]
                held[j]=True;u[j]+=q*(1-c)/x;cb[j]+=q;cash-=q;got+=q/goal[j];turn+=q/nav[d-1];costs+=q*c/nav[d-1]
        v=cash;iv=0.
        for j in range(nS):
            if held[j]:
                if vw[d,j]>0:lp[j]=vw[d,j]
                v+=u[j]*lp[j];iv+=u[j]*lp[j]
        nav[d]=v;inv+=iv/v
    nd=nD-start
    return nav,np.array([got/max(want,1e-9),inv/nd,turn/nd*250,costs/nd*250,sdays/max(sells,1),wins/max(ntr,1),ntr])
