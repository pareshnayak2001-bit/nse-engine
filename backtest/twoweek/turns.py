"""Part B: turning points. Every signal counted, bought at the next open."""
from base import *
Z=load(); F,Cf,Hf,Lf,Of=feats(Z); D,S,el,yr=Z['D'],Z['S'],Z['el'],Z['yr']; n,m=Cf.shape; df=pd.DataFrame; TV=df(Z['TV']).fillna(0)
sh=lambda a,k=1:df(a).shift(k).to_numpy(); mx=lambda a,w:df(a).rolling(w,min_periods=int(w*.8)).max().to_numpy(); mn=lambda a,w:df(a).rolling(w,min_periods=int(w*.8)).min().to_numpy()
r1,tv1=F['r1'],F['tv1']; rng=Hf-Lf; cp=F['cpos']; up200=(F['ma200']>0)&(F['ma50_200']>0); strong=up200&(F['r252']>.3)
h60=mx(Hf,60); l10=mn(Lf,10); l5=mn(Lf,5); l20p=sh(mn(Lf,20)); h20p=sh(mx(Hf,20)); ma50=Cf/(1+F['ma50']); ma200=Cf/(1+F['ma200'])
fall=l10/h60-1; off=Cf/l10-1; w=lambda a,b:(mx(Hf,b)-mn(Lf,b))/Cf if a==0 else sh((mx(Hf,b)-mn(Lf,b))/Cf,a)
vcp=up200&(F['hi252']>-.25)&(w(0,10)<.10)&(w(0,10)<.6*w(10,20))&(w(10,20)<.8*w(30,30))&(F['tv20']<1)
near=df(vcp).rolling(5,min_periods=1).max().shift(1).fillna(0).to_numpy()>0
low1=sh(mn(Lf,15),8); low2=mn(Lf,8); mid=sh(mx(Hf,8),4)
def strend_w():
    wk=D.to_period('W-FRI'); wi=pd.factorize(wk)[0]; g=lambda a,f:getattr(df(a,index=D).groupby(wk),f)().to_numpy(); c,h,l=g(Cf,'last'),g(Hf,'max'),g(Lf,'min'); p=np.vstack([np.full((1,m),np.nan),c[:-1]])
    a=df(np.fmax(h-l,np.fmax(abs(h-p),abs(l-p)))).ewm(alpha=.1,adjust=False,min_periods=10).mean().to_numpy(); u=(h+l)/2+3*a; f=(h+l)/2-3*a; s=np.ones(c.shape,bool)
    for i in range(1,len(c)):
        u[i]=np.where(np.isnan(u[i-1])|(u[i]<u[i-1])|(c[i-1]>u[i-1]),u[i],u[i-1]); f[i]=np.where(np.isnan(f[i-1])|(f[i]>f[i-1])|(c[i-1]<f[i-1]),f[i],f[i-1]); s[i]=np.where(np.isnan(c[i])|np.isnan(a[i]),s[i-1],np.where(s[i-1],~(c[i]<f[i]),c[i]>u[i]))
    last=np.r_[wi[1:]!=wi[:-1],True]; o=np.zeros((n,m),bool); fl=s&~np.vstack([s[:1],s[:-1]]); o[last]=fl[wi[last]]; return o
PT={
 'VCP: tight ranges near the high, then breakout on volume':near&(Cf>h20p)&(tv1>1.5),
 'VCP: same, any volume':near&(Cf>h20p),
 'VCP: bought inside the tight base, no breakout yet':vcp,
 'V recovery: fell 20%+, up 10%+ from a low made in the last 10 days':(fall<-.2)&(off>=.10)&(r1>0),
 'V recovery in a long-term uptrend share':(fall<-.2)&(off>=.10)&(r1>0)&up200,
 'Deep V: fell 35%+, up 15%+ from the low':(fall<-.35)&(off>=.15)&(r1>0),
 'Panic day reversal: -15% in 5 days, then closes near its high on volume':(sh(F['r5'])<-.15)&(cp>.7)&(r1>.02)&(tv1>1.5),
 'Hammer at a 20-day low in an uptrend':up200&(Lf<l20p)&(cp>.7)&(rng/Cf>.03),
 'Undercut and rally: breaks the 20-day low, closes back above':(Lf<l20p)&(Cf>l20p)&(cp>.6)&(r1>0),
 'Bounce off the 50-day average in a strong share':strong&(Lf<=ma50*1.01)&(Cf>ma50)&(cp>.6)&(r1>.01),
 'Back above the 50-day average, strong share':strong&(Cf>ma50)&(sh(F['ma50'])<0),
 'Back above the 200-day average':(F['ma200']>0)&(sh(F['ma200'])<0)&(mn(F['ma200'],20)<-.05),
 'Double bottom: second low within 3%, closes above the middle peak':(abs(low2/low1-1)<.03)&(Cf>mid)&(mid>1.08*low1)&(low1/h60-1<-.15),
 'Oversold (RSI under 30) turns up':(sh(F['rsi'])<30)&(r1>.01)&(cp>.6),
 'Big day: +8% or more on 5 times normal volume':(r1>=.08)&(tv1>=5)&(cp>.6),
 'Gap up 4%+ that holds, 3 times volume':(F['gap']>=.04)&(r1>=.04)&(tv1>=3)&(cp>.5),
 'New 52-week high after a 3-month base':(Cf>sh(mx(Hf,252)))&(w(1,60)<.3),
 'Weekly SuperTrend turns up':strend_w(),
}
a0=int(np.searchsorted(D.values,np.datetime64('2005-01-01'))); f10,lock=fwd(Z,Cf,Of,10); f21,_=fwd(Z,Cf,Of,21); f63,_=fwd(Z,Cf,Of,63)
E=el.copy(); E[:a0]=False
base={h:np.nanmean(np.where(E,f,np.nan),1) for h,f in((10,f10),(21,f21),(63,f63))}
# the live system's own hunting ground: top 50 momentum shares, size rank 101-500, live trend filter
rkk=df(np.where(el,Z['adv'],np.nan)).rank(axis=1,ascending=False).to_numpy(); q_=np.where(el&(rkk>100)&(rkk<=500),1.,np.nan); v9=np.nanquantile(F['vol252']*q_,.9,axis=1)[:,None]
T50=df(np.where((q_==1)&up200&(F['hi252']>=-.25)&(F['vol252']<=v9),F['mom'],np.nan)).rank(axis=1,ascending=False).to_numpy()<=50; T50&=E
b50=np.nanmean(np.where(T50,f21,np.nan),1)
def first(s):       # a pattern counts once per share in 10 sessions
    s=s&E; o=np.zeros_like(s); last=np.full(m,-99)
    for d in range(a0,n):
        q=s[d]&(d-last>10); o[d]=q; last[q]=d
    return o
def tst(d,x):       # averaged by month so that crowded days don't count as many
    M=pd.Series(x).groupby(D[d].to_period('M')).mean(); return M.mean()/M.std()*len(M)**.5 if len(M)>5 else np.nan
# winners: top 20 of each window, with the low before the run
W=np.arange(n-1-H,a0,-H)[::-1]; cl=df(Z['C']).ffill().to_numpy(); WN=[]
for d in W:
    e=np.nonzero(el[d])[0]; x=cl[d+H,e]/cl[d,e]-1
    for j in e[np.argsort(-x)[:20]]:
        a=max(a0,d-10); k=a+int(np.argmin(np.where(np.isfinite(Lf[a:d+H,j]),Lf[a:d+H,j],1e18))); WN.append((d,j,k,cl[d+H,j]/Lf[k,j]-1))
if __name__=='__main__':
    SG={k:first(np.nan_to_num(v).astype(bool)) for k,v in PT.items()}; np.savez_compressed(LAB+'/sig.npz',**{f'p{i}':np.packbits(v) for i,v in enumerate(SG.values())},names=np.array(list(SG)))
    rows=[]
    for k,s in {**SG,'Any share, any day':E}.items():
        d,j=np.nonzero(s&np.isfinite(f10)); x=f10[d,j]; ex=x-base[10][d]-.006; z=dict(pattern=k,signals=len(d),per_year=len(d)/((n-a0)/250),locked=(s&lock).sum()/max(1,s.sum()),ret10=x.mean(),net_vs_avg10=ex.mean(),med10=np.median(x),up=(x>0.006).mean(),win20=(x>=.2).mean(),lose10=(x<=-.1).mean(),t10=tst(d,ex))
        h=yr[d]<2016; z['first']=ex[h].mean(); z['second']=ex[~h].mean()
        d2,j2=np.nonzero(s&np.isfinite(f21)); ex=f21[d2,j2]-base[21][d2]-.006; z['net21']=ex.mean(); z['t21']=tst(d2,ex)
        d2,j2=np.nonzero(s&np.isfinite(f63)); ex=f63[d2,j2]-base[63][d2]-.006; z['net63']=ex.mean(); z['t63']=tst(d2,ex)
        d2,j2=np.nonzero(s&T50&np.isfinite(f21)); ex=f21[d2,j2]-b50[d2]; z['in_top50_n']=len(d2); z['in_top50_net21']=ex.mean(); z['in_top50_t']=tst(d2,ex)
        if k in SG: z['recall']=np.mean([s[max(0,q):q+4,j].any() for _,j,q,_ in WN])
        rows.append(z)
    T=pd.DataFrame(rows); T.to_csv('results/turns.csv',index=False,float_format='%.4f'); print((T.set_index('pattern')*1).round(3).to_string())
    anyp=np.zeros((n,m),bool)
    for s in SG.values(): anyp|=s
    print('winners with any signal within 3 days of the low',np.mean([anyp[q:q+4,j].any() for _,j,q,_ in WN]),'eligible share-days that start such a 4-day span',np.mean(df(anyp[::-1]).rolling(4,min_periods=1).max().to_numpy()[::-1][E]))
    print('average run from exact low to window end',np.mean([x[3] for x in WN]))
