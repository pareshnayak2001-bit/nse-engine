import sys;from run import *
from gsim import simulate2
NM=['has','fin','cash1','cash3','de1','de2','jump','intc','thin','grow','prof'];LG=sys.argv[1] if len(sys.argv)>1 else '90'
Z=dict(zip(NM,np.load(LAB+f'/flags{LG}.npz')['A']))
cg=lambda s:100*((s.iloc[-1]/s.iloc[0])**(365.25/(s.index[-1]-s.index[0]).days)-1);dd=lambda s:100*(s/s.cummax()-1).min()
S0=int(np.searchsorted(dates.values,np.datetime64('2018-07-02')));H='2022-06-30';sdt=dates[sd]
mids=np.where(trend(uni('mid')),live(uni('mid')),np.nan);ms=np.where(trend(uni('midsmall')),live(uni('midsmall')),np.nan)
cash=Z['cash1']|Z['cash3'];debt=Z['de1'];n=sum(x.astype(int) for x in(cash,debt,Z['jump'],Z['intc'],Z['thin']));Z0=np.zeros_like(debt)
RULES={'today':Z0,'cash neg last yr':Z['cash1'],'cash neg 3y':Z['cash3'],'D/E>1':debt,'D/E>2':Z['de2'],'SBC type: cash+D/E>1':cash&debt,'strict: cash+D/E>2':cash&Z['de2'],'2+ signs':n>=2,'3+ signs':n>=3}
def g10(ms_):
    r=np.argsort(np.argsort(-np.where(np.isfinite(ms_),ms_,-np.inf),1,kind='stable'),1);b=np.where((r<50)&np.isfinite(ms_),ms_,np.nan);k=np.where(Z['grow']&Z['prof'],b+100,b);return np.where(Z['cash1'],np.nan,k),k
def bk(b,k_,k,F,sell,cm=1.):
    b=np.where(F,np.nan,b);RK=topk(k_,20)
    if sell:
        x=np.take_along_axis(F,np.maximum(RK,0),1);RK=np.where(x,-1,RK);RK=np.take_along_axis(RK,np.argsort(RK<0,axis=1,kind='stable'),1)
    R=topk(b);e=K['expo'];sr=-np.ones(nD,np.int64);s=SIG[k];s=s[ix[s]>=0];sr[s]=ix[s];fl=np.nonzero(np.diff(e)!=0)[0]+1;fl=fl[ix[fl]>=0];sr[fl]=ix[fl]
    return pd.Series(simulate2(C,ST,sr,R,RK,False,np.ones(R.shape),e,K['GROW'],K['dgap'],aprl,yr-1,cost*cm,cday,10,0,.25,S0,True,True,False,0)[0],dates)[S0:]
def books(F,sell,d=None,cm=1.):
    a,b=mids,ms
    if d is not None:a,b=a.copy(),b.copy();a[:,d]=np.nan;b[:,d]=np.nan
    m=(bk(a,a,0,F,sell,cm)+bk(a,a,10,F,sell,cm))/2;gb,gk=g10(b);g=bk(gb,gk,0,F,sell,cm);return m,g,.5*m+.5*g
if __name__=='__main__':
    rng=np.random.default_rng(5);DR=[None]+[rng.choice(nS,int(.15*nS),replace=False) for _ in range(16)]
    print('end',dates[-1],'| avg of 17: [all, early, late, worst fall] per book; actual split; wins');base=None;O=[]
    for nm,F in RULES.items():
        for sell in((0,) if nm=='today' else(0,1)):
            T=[];Y=None
            for i,d in enumerate(DR):
                B=books(F,sell,d);T.append([f(s) for s in B for f in(cg,lambda s:cg(s[:H]),lambda s:cg(s[H:]),dd)])
                if i==0:
                    y=B[2].resample('YE').last();y=pd.concat([B[2].iloc[:1],y]).pct_change().dropna();Y=[round(100*v) for v in y]
            T=np.array(T);base=T if base is None else base;m=T.mean(0).round(1)
            print(f"{nm+(' +sell' if sell else ''):28s} MID {m[:4].tolist()} G10 {m[4:8].tolist()} SPLIT {m[8:].tolist()} actual {T[0][[0,4,8,11]].round(1).tolist()} better {(T[:,8]>base[:,8]+1e-9).sum()}/17 yrs {Y}",flush=True)
