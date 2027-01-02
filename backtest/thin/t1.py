from tlib import *
print('companies',nS,'vanished',gone.sum());i=-1
print('shares now per group',{n:int(GM[n][i].sum()) for n in GM})
P=pd.DataFrame(X['A']).ffill().to_numpy()
def fwd(h):
    o=np.full((len(me),nS),np.nan)
    for a in range(len(me)-h):o[a]=P[me[a+h]]/F['P'][a]-1      # vanished share: last price
    return o
f1,f12=fwd(1),fwd(12)
rows=[]
for n in GM:
    m=GM[n].copy();m[:S0]=False;q={}
    a1=np.where(m,np.clip(f1,-1,3),np.nan);a12=np.where(m,np.clip(f12,-1,20),np.nan);e=np.nanmean(a1,1)
    def yr(a,b):
        s=e[(md>=a)&(md<b)&np.isfinite(e)];return 100*(np.prod(1+s)**(12/len(s))-1)
    v=a12[np.isfinite(a12)];g=np.where(m,gone[None,:]&(last[None,:]<me[:,None]+252),0)[S0:-12]
    rows.append([n,int(np.nanmean(m[S0:].sum(1))),yr('2011-12-01','2027-02-01'),yr('2011-12-01','2019-12-15'),yr('2019-12-15','2027-02-01'),100*v.mean(),100*np.median(v),100*(v>1).mean(),100*(v<-.4).mean(),100*(v>0).mean(),100*np.nanmedian(np.where(m,F['sp'],np.nan)),100*g.sum()/m[S0:-12].sum(),100*np.nanmean(np.where(m,F['td'],np.nan))])
T=pd.DataFrame(rows,columns='group shares ew_yr h1 h2 avg12 mid12 doubled fell40 up spread% vanish1y traded_days'.split());print(T.round(1).to_string())
T.to_csv('t1.csv',index=False)
j=[x for x in range(nS) if names.SC_CODE.iloc[x]=='509438'][0];print('BENARES',k[j])
for a in range(0,len(me),12):print(md[a].date(),'adv lakh',round(F['adv'][a,j]/1e5,2),'days',round(float(F['td'][a,j]),2),'spread%',round(100*float(F['sp'][a,j]),2),'P',round(float(F['P'][a,j]),1),'raw',float(F['raw'][a,j]))
print('now',F['adv'][-1,j]/1e5,F['td'][-1,j],F['sp'][-1,j],F['P'][-1,j],'locks',X['up'][-250:,j].sum(),X['dn'][-250:,j].sum())
