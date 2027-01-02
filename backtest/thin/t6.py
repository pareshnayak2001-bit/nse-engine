from tlib import *
from tsim2 import sim as sim2
K=np.load(L+'/ctx.npz');kd=pd.DatetimeIndex(K['dates']);i=kd.get_indexer(d,method='ffill');E=K['expo'][i];Gg=np.ones(nD)
gi=pd.Series(np.cumprod(K['GROW']),index=kd).reindex(d,method='ffill').to_numpy();Gg[1:]=gi[1:]/gi[:-1];Gg=np.nan_to_num(Gg,nan=1.)
def run2(T,N,Kr,m,every,rule,part=.1,hsm=1.,hair=0.):
    sig=-np.ones(nD,np.int64);ix=[a for a in range(S0,len(me)) if (md[a].year*12+md[a].month-1-m)%every==0 and me[a]<nD-1];sig[me[ix]]=ix;st=me[ix[0]]+1
    e=E if rule else np.ones(nD);fl=np.nonzero(np.diff(e))[0]+1;cur=np.maximum.accumulate(sig)
    for f in fl:
        if f>=st and f<nD-1 and sig[f]<0:sig[f]=cur[f]
    nav,x=sim2(X['vw'],X['V'],X['up'],X['dn'],last,HS*hsm,cday,aprl,sig,T,N,float(Kr),part,.0015,st,True,hair,.06,40,False,e,Gg if rule else np.r_[1.,1.06**(np.diff(cday)/365.25)]);return nav,x,st
def bk(n,T,N,Kr,every,rule,**kw):
    R=[]
    for m in range(0,every) if every>1 else [0]:
        nav,x,st=run2(T,N,Kr,m,every,rule,**kw);v=nav[st:];R.append([cg(nav,st,'2012-01-01','2027-01-02'),cg(nav,st,'2012-01-01','2020-01-01'),cg(nav,st,'2020-01-01','2027-01-02'),(v/np.maximum.accumulate(v)-1).min(),*x])
    line(n,dict(zip(['cagr','h1','h2','dd','filled','invested','turn','cost','selldays','win','ntr'],np.mean(R,0))))
if __name__=='__main__':
    for g in('1-10 lakh','10 lakh-1 Cr','1-5 Cr'):
        m=GM[g];T=top(np.where(trend(m),mom(m),np.nan),20);tm=m&(F['P']>F['ma200'])&(F['hi']>=.75)
        v=np.where(m,F['vol'],np.nan);q=np.nanquantile(v,.9,axis=1)[:,None];T2=top(np.where(tm&(v<=q),mom(m),np.nan),20)
        for ev in(1,3):
            for nm,t in(('momentum',T),('MID 10 picking rule',T2)):bk(f'{g} {nm} 20, every {ev}m, gold rule',t,20,5e5,ev,True)
        if g=='10 lakh-1 Cr':
            for kw in(dict(hsm=.5),dict(hsm=2.),dict(hsm=0.),dict(hair=.5),dict(part=.05)):bk(f'{g} MID rule 3m {kw}',T2,20,5e5,3,True,**kw)
            bk(f'{g} MID rule 3m Rs 50 lakh',T2,20,5e6,3,True);bk(f'{g} MID rule 3m no gold rule',T2,20,5e5,3,False);bk(f'{g} MID rule 3m top 10',T2,10,5e5,3,True)
    # paper average compounded yearly, before costs (check on the random books)
    P=pd.DataFrame(X['A']).ffill().to_numpy()
    for g in GM:
        r=[np.nanmean(np.where(GM[g][a],P[me[a+12]]/F['P'][a]-1,np.nan)) for a in range(S0+1,len(me)-12,12)];md_=[np.nanmedian(np.where(GM[g][a],P[me[a+12]]/F['P'][a]-1,np.nan)) for a in range(S0+1,len(me)-12,12)]
        print(g,'whole group, bought each Dec:',round(100*(np.prod(1+np.array(r))**(1/len(r))-1),1),[int(100*x) for x in r],'middle',[int(100*x) for x in md_])
    j=[x for x in range(nS) if names.SC_CODE.iloc[x]=='509438'][0];s=pd.Series(X['A'][:,j],index=d).dropna()
    v=pd.Series(X['V'][:,j]/1e5,index=d)
    print('Benares worst fall',(s/s.cummax()-1).min(),(s/s.cummax()-1).idxmin(),'peak',s.idxmax(),s.max())
    for a in('2012-01-02','2020-01-01','2024-01-01','2025-01-01','2026-01-01'):
        q=s[s.index>=a];print(a,q.iloc[0],q.iloc[-1],round(100*((q.iloc[-1]/q.iloc[0])**(365.25/(q.index[-1]-q.index[0]).days)-1),1),'median lakh/day',round(v[v.index>=a].median(),2))
    print(v.groupby(v.index.year).median().round(2).to_dict(),'no-trade days',(v==0).groupby(v.index.year).sum().to_dict());f=pd.read_csv('/home/user/nse-engine/backtest/crash_data/nifty500.csv',parse_dates=['date']).set_index('date')['v'];print('N500',f.index[0],f.index[-1],[(a,round(100*((f.iloc[-1]/f[f.index>=a].iloc[0])**(365.25/(f.index[-1]-pd.Timestamp(a)).days)-1),1)) for a in('2012-01-02','2020-01-01','2024-01-01')])
