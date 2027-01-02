"""Idea 5: one-month momentum in heavily traded shares (Medhat and Schmeling 2022). Free history has no share counts back to 2010, so 'heavily traded' = last month's traded value against the share's own yearly level."""
from book import *
F=r0.F; t250,mid=uni('top250'),uni('mid'); P=np.load(LAB+'/panel.npz',allow_pickle=True); ks=np.isin(P['syms'],r0.syms); assert (P['syms'][ks]==r0.syms).all()
TV=pd.DataFrame(P['TV'][:,ks]).fillna(0); ab=(TV.rolling(21,min_periods=15).mean()/TV.rolling(250,min_periods=200).mean()).to_numpy()[r0.sd]; cd_=pd.DataFrame(r0.C).ffill(limit=5); r21=(cd_/cd_.shift(21)-1).to_numpy()[r0.sd]
V={'MID 10 (live)':W(trend(mid),live(mid))}
for u,m_ in(('largest 250',t250),('rank 101-250',mid)):
    p=pr(ab,m_); q=pr(r21,m_)
    for nm,c in(('any trading',m_),('trading in top 20%',m_&(p>=.8)),('trading in top 20%, live trend filter',trend(m_)&(p>=.8))): V[f'{u}: best last month, {nm}']=W(c,r21)
V['MID 10 score + one-month momentum, equal']=W(trend(mid),pr(live(mid),trend(mid))+pr(r21,trend(mid)))
R=[]
for k,s in V.items(): R.append(dict(rule=k,**st(book(s)))); 
T=pd.DataFrame(R); T.to_csv('results/stm.csv',index=False,float_format='%.1f'); print(T.round(1).to_string())
