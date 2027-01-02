"""Divergence trades on bars. Arrays are bars x symbols (or x 1). Long side; shorts use mirrored prices (see flip)."""
import numpy as np
from numba import njit
def ema(x,n):
    a=2/(n+1); y=np.full(x.shape,np.nan); s=np.full(x.shape[1],np.nan); c=np.zeros(x.shape[1])
    for i in range(len(x)):
        v=x[i]; ok=np.isfinite(v); new=ok&~np.isfinite(s); s=np.where(new,v,np.where(ok,s+a*(v-s),s)); c+=ok; y[i]=np.where(c>=n,s,np.nan)
    return y
def indicators(H,L,C):
    m=ema(C,12)-ema(C,26); d=np.diff(C,axis=0,prepend=C[:1]); d=np.where(np.isfinite(d),d,0)
    def w(x,n=14):
        y=np.zeros(x.shape); s=np.zeros(x.shape[1])
        for i in range(len(x)): s=s+(x[i]-s)/n; y[i]=s
        return y
    u,dn=w(np.maximum(d,0)),w(np.maximum(-d,0)); rsi=100*u/np.maximum(u+dn,1e-12)
    pc=np.vstack([C[:1],C[:-1]]); tr=np.fmax(H,pc)-np.fmin(L,pc); return m,rsi,w(np.where(np.isfinite(tr),tr,0))
@njit(cache=True)
def setup(H,L,V,M,R,A,i,j,p1,minleg):
    """type 0 regular / 1 hidden / -1 none, number of divergences, low, leg"""
    lo=L[i,j]; typ=-1
    if lo<L[p1,j] and M[i,j]>M[p1,j]: typ=0
    elif lo>L[p1,j] and M[i,j]<M[p1,j]: typ=1
    hi=-1e18
    for z in range(p1,i): hi=max(hi,H[z,j])
    leg=hi-lo
    if typ<0 or leg<minleg*A[i,j] or leg<=0: return -1,0,lo,leg
    nd=1
    if (typ==0 and R[i,j]>R[p1,j]) or (typ==1 and R[i,j]<R[p1,j]): nd+=1
    if V[i,j]<V[p1,j]: nd+=1
    return typ,nd,lo,leg
@njit(cache=True)
def trades(O,H,L,C,V,M,R,A,OK,K,tgt,ent,ttl,maxhold,minleg,sess,kind,strict,out):
    """out: sym, signal bar, entry bar, exit bar, entry, exit, stop, target, type(0 regular,1 hidden), ndiv, why(1 target,0 stop,2 time,3 session), leg
    sess: session id per bar (trades and swings stay inside one session) or all zeros. kind: +1 long, -1 mirrored (only changes nothing here, kept for the log)."""
    n,m=C.shape; t=0
    for j in range(m):
        p1=-1; free=0; i=60
        while i<n-1:
            # newest confirmed swing low at i-K
            c=i-K
            if c-K>=0 and np.isfinite(L[c,j]):
                ok=True
                for z in range(c-K,c+K+1):
                    if not np.isfinite(L[z,j]) or (z!=c and L[z,j]<L[c,j]) or sess[z]!=sess[i]: ok=False;break
                if ok: p1=c
            if i<free or p1<0 or not OK[i,j] or i-p1<5 or i-p1>60 or sess[p1]!=sess[i] or not np.isfinite(C[i,j]) or not np.isfinite(M[p1,j]): i+=1; continue
            ok=True
            for z in range(i-K,i):
                if not np.isfinite(L[z,j]) or L[z,j]<L[i,j]: ok=False;break
            if not ok: i+=1; continue
            typ,nd,lo,leg=setup(H,L,V,M,R,A,i,j,p1,minleg)
            if typ<0: i+=1; continue
            trg=lo+ent*leg; tp=lo+tgt*leg; st=lo-.0002*abs(lo); e=-1
            for z in range(i+1,min(i+1+ttl,n)):
                if sess[z]!=sess[i]: break
                if not np.isfinite(C[z,j]): continue
                if O[z,j]>=tp: break
                if H[z,j]>=trg and O[z,j]>st: e=z;break
                if L[z,j]<lo: break
            if e<0: i+=1; continue
            px=max(trg,O[e,j]); x=-1.; why=-1; q=e; last=e
            for z in range(e,min(e+maxhold+1,n)):
                if sess[z]!=sess[i]: x=C[last,j]; q=last; why=3; break
                if not np.isfinite(C[z,j]):
                    if z-last>10: x=C[last,j]; q=z; why=2; break
                    continue
                last=z; q=z
                if z>e and O[z,j]<=st: x=O[z,j]; why=0; break
                if z>e and O[z,j]>=tp: x=O[z,j]; why=1; break
                if z==e and not strict:
                    if C[z,j]<=st: x=st; why=0; break
                elif L[z,j]<=st: x=st; why=0; break
                if H[z,j]>=tp: x=tp; why=1; break
            if why<0: x=C[last,j]; q=last; why=2
            if t<len(out):
                out[t,0]=j;out[t,1]=i;out[t,2]=e;out[t,3]=q;out[t,4]=px;out[t,5]=x;out[t,6]=st;out[t,7]=tp;out[t,8]=typ;out[t,9]=nd;out[t,10]=why;out[t,11]=leg
            t+=1; free=q+1; i+=1
    return t

@njit(cache=True)
def trades_fine(H,L,C,V,M,R,A,K,tgt,ent,ttl,maxhold,minleg,sess,end,FO,FH,FL,FC,fs,out):
    """One symbol. Signals on slow bars, fills on 1-minute bars so the order of events inside a slow bar is known.
    end[i] = first 1-minute index after slow bar i. fs = session id of each 1-minute bar."""
    n=len(C); N=len(FC); t=0; p1=-1; free=0
    for i in range(60,n-1):
        c=i-K; ok=True
        for z in range(c-K,c+K+1):
            if (z!=c and L[z,0]<L[c,0]) or sess[z]!=sess[i]: ok=False;break
        if ok: p1=c
        if end[i]<free or p1<0 or i-p1<5 or i-p1>60 or sess[p1]!=sess[i]: continue
        ok=True
        for z in range(i-K,i):
            if L[z,0]<L[i,0]: ok=False;break
        if not ok: continue
        typ,nd,lo,leg=setup(H,L,V,M,R,A,i,0,p1,minleg)
        if typ<0: continue
        trg=lo+ent*leg; tp=lo+tgt*leg; st=lo-.0002*abs(lo); e=-1
        for z in range(end[i],end[min(i+ttl,n-1)]):
            if fs[z]!=sess[i] or FO[z]>=tp: break
            if FH[z]>=trg and FO[z]>st: e=z;break
            if FL[z]<lo: break
        if e<0: continue
        px=max(trg,FO[e]); lim=end[min(i+ttl+maxhold,n-1)]; x=FC[e]; why=2; q=e
        for z in range(e,min(lim,N)):
            if fs[z]!=sess[i]: why=3;break
            q=z; x=FC[z]
            if z>e and FO[z]<=st: x=FO[z];why=0;break
            if z>e and FO[z]>=tp: x=FO[z];why=1;break
            if FL[z]<=st: x=st;why=0;break
            if FH[z]>=tp: x=tp;why=1;break
        out[t,0]=0;out[t,1]=i;out[t,2]=e;out[t,3]=q;out[t,4]=px;out[t,5]=x;out[t,6]=st;out[t,7]=tp;out[t,8]=typ;out[t,9]=nd;out[t,10]=why;out[t,11]=leg
        t+=1; free=q+1
    return t
