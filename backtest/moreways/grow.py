"""The results-jump signal beside and inside GROWTH 10 (2017 on). GROWTH 10 copy: growers first, negative-cash-flow shares skipped."""
import sys,os; M_=os.environ['LAB_CODE']+'/../mlstop/growth.py'; src=open(M_).read(); a=src.index("Z=np.load(LAB+'/exits.npz')"); src=src[:a]+src[src.index('GS={};CF={}'):]; src=src.split("out=[f'Stock-days")[0]; __file__=M_; exec(src)
Q=np.load(LAB+'/Q.npy'); ev_=np.load(LAB+'/ev.npz'); off=len(dates)-len(ev_['e5']); E3,E5=[np.r_[np.ones(off),ev_[k]] for k in('e3','e5')]
print('no growth data for',f'{100*miss/tot:.0f}% of stock-days','files',len(GS))
def reorder(R,f):
    O=-np.ones_like(R)
    for i in range(len(R)):
        s=[j for j in R[i] if j>=0]; o=f(i,s); O[i,:len(o)]=o
    return O
up=lambda i,j:Q[i,j]>=.05; dn=lambda i,j:Q[i,j]<=-.05
def grow(i,j): return yoy(syms[j],'eps',dates[sd[i]],7)>=.5 and yoy(syms[j],'sales',dates[sd[i]],7)>=.3
def three(i,s): G={j:grow(i,j) for j in s}; return sorted(s,key=lambda j:-(G[j]*2+up(i,j)))      # stable: momentum order kept
def jump(i,s): G={j:grow(i,j) for j in s}; return sorted(s,key=lambda j:-(up(i,j)*2+G[j]))
def both(i,s): G={j:grow(i,j) for j in s}; return sorted(s,key=lambda j:-(float(up(i,j))+G[j]))
V={'GROWTH 10 (live)':G7,'growth results used 60 days late':G60,'growers first, then results jump':reorder(G7,three),'results jump first, then growers':reorder(G7,jump),'one point each':reorder(G7,both),'GROWTH 10, skip last results -5%':reorder(G7,lambda i,s:[j for j in s if not dn(i,j)]),'results jump first, no growth data used':reorder(T,lambda i,s:sorted(s,key=lambda j:-int(up(i,j))))}
f=lambda R:{q:book(R,q,start=A0)[0] for q in(0,5,10,15)}; b=f(M); mid=[.5*b[0]+.5*b[10],.5*b[5]+.5*b[15]]; O=[]
def add(k,vs): O.append([k]+list(np.mean([st(v) for v in vs],0)))
add('MID 10',mid); g=None
for k,R in V.items():
    x=f(R); g=g or x; add(k,list(x.values())); add('   50/50 with MID 10',[.5*mid[p]/mid[p][A0]+.5*x[q]/x[q][A0] for p,q in((0,0),(1,5),(0,10),(1,15))])
GOLD,CASH=np.cumprod(K['gret']),np.cumprod(K['cash'])
def mx(ws):
    ws=tuple(ws)+(0,)*(6-len(ws))   # yearly reset in April
    o=[]
    for p,q in((0,0),(1,5),(0,10),(1,15)):
        L_=[mid[p],g[q],E5,E3,GOLD,CASH]; c=np.array(ws,float); r=np.ones(nD)
        for d in range(A0+1,nD):
            c=c*[x[d]/x[d-1] for x in L_]; r[d]=c.sum()
            if aprl[d]: c=np.array(ws)*r[d]
        o.append(r)
    return o
add('Results-jump book 5%',[E5]); add('Results-jump book 3%',[E3])
for k,w in(('LIVE 50 MID / 50 GROWTH',(.5,.5,0,0)),('40 / 40 / 20 results-jump',(.4,.4,.2,0)),('one third each',(1/3,1/3,1/3,0)),('50 MID / 50 results-jump',(.5,0,.5,0)),('50 GROWTH / 50 results-jump',(0,.5,.5,0)),('one third each, 3% book',(1/3,1/3,0,1/3)),('control: 40 / 40 / 20 gold',(.4,.4,0,0,.2)),('control: a third in gold',(1/3,1/3,0,0,1/3)),('control: a third in cash',(1/3,1/3,0,0,0,1/3))): add(k,mx(w))
T_=pd.DataFrame(O,columns=['rule','2017-26','2017-20','2021-26','worst fall','worst year']); T_.to_csv(os.path.join(os.environ['MW'],'results/grow.csv'),index=False,float_format='%.1f'); print(T_.round(1).to_string())
x=pd.DataFrame({'mid':mid[0],'g':g[0],'e5':E5},index=dates)[A0:]; print(x.pct_change().corr().round(2)); print((100*x.resample('YE').last().pct_change()).round(0).T.to_string())
