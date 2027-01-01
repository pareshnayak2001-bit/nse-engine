from risky import *
Cf=pd.DataFrame(C).ffill(limit=10).to_numpy()
def picks(buys,ks):
    R=topk(buys,10);o=[]
    for k in ks:
        for s in SIG[k]:
            i=ix[s]
            if i<0 or s<S0 or s+64>=nD or K['expo'][s]<=0:continue
            for j in R[i]:
                if j<0:continue
                p=Cf[s+1:s+65,j];o.append((s,i,j,p[-1]/p[0]-1,np.nanmin(p[3:]/p[:-3]-1)))
    return pd.DataFrame(o,columns='s i j f w3'.split())
gb,gk=g10(ms)
for nm,b,ks in(('MID 10',mids,(0,10)),('GROWTH 10',gb,(0,))):
    P_=picks(b,ks);P_['has']=Z['has'][P_.i,P_.j];print(nm,len(P_),'with accounts %.0f%%'%(100*P_.has.mean()))
    for r,F in RULES.items():
        x=F[P_.i,P_.j] if r!='today' else ~(n>=1)[P_.i,P_.j];q=P_[x];a=P_[~x]
        if r=='today':r='no sign at all'
        st=lambda q:'n %4d (%d shares) avg %.1f med %.1f | fell20+ %.0f%% rose30+ %.0f%% | 25%%+ drop in 3 days %.1f%%'%(len(q),q.j.nunique(),100*q.f.mean(),100*q.f.median(),100*(q.f<=-.2).mean(),100*(q.f>=.3).mean(),100*(q.w3<=-.25).mean())
        print(f'{r:24s}',st(q) if len(q) else 'none','  || rest',st(a))
    F=RULES['SBC type: cash+D/E>1'];q=P_[F[P_.i,P_.j]];g=q.groupby('j').agg(n=('f','size'),f=('f','mean'),first=('s','min'));g['sym']=syms[g.index];g['first']=dates[g['first']].strftime('%Y-%m');print(g.sort_values('f').assign(f=(100*g.f).round()).to_string(index=False))
    c=P_[P_.w3<=-.25].assign(sym=lambda d:syms[d.j.astype(int)],nsign=lambda d:n[d.i,d.j],d=lambda d:dates[d.s].strftime('%Y-%m'));print('crashes',[(r.sym,r.d,int(r.nsign),round(100*r.w3)) for r in c.itertuples()])
j=list(syms).index('SBC');print('SBC flags by signal',[(str(sdt[i])[:10],[k for k in Z if Z[k][i,j]],int(rank[i,j])) for i in range(len(sd)-8,len(sd))])
