"""What shares that passed the same trend rules did next, by price and by size group (signal day to signal day, bought a day later, before costs)."""
from lib import *
Cf=pd.DataFrame(C).ffill(limit=10).to_numpy(); q=[i for i,d in enumerate(sd) if d in set(SIG(0))|set(SIG(10)) and d>=S00 and d+64<nD]
def grp(s,top,h):
    R=topk(s,top); a=[]; yy=[]
    for i in q:
        j=R[i]; j=j[j>=0]; d=sd[i]
        if len(j)>=5: r=Cf[d+1+h,j]/Cf[d+1,j]-1; r=r[np.isfinite(r)]; a.append(r); yy.append(yr[d])
    m=np.array([x.mean() for x in a]); A=np.concatenate(a); yy=np.array(yy); return [len(A),100*m.mean(),100*m[yy<2013].mean(),100*m[yy>=2013].mean(),100*np.median(A),100*(A>=.4).mean(),100*(A<=-.2).mean()]
rows=[]
for nm,a in{'MID 10 pool: size 101-250, Rs 50+':(101,250,50,None),'size 251-500, Rs 50+':(251,500,50,None),'size 501-750, Rs 50+':(501,750,50,None),'size 751-1000, Rs 50+':(751,1000,50,None),'size 501-1000, Rs 50+, traded 1-5 Cr too (NELCAST)':(501,1000,50,None,1),'size 101-250, Rs 10-50 (SYNCOMF)':(101,250,10,50),'size 101-500, Rs 10-50 (SYNCOMF)':(101,500,10,50),'size 501-1000, Rs 10-50':(501,1000,10,50)}.items():
    s=score(*a)
    for t in(10,999):
        for h in(21,63): rows.append([nm,'top 10' if t==10 else 'all passing',h,*grp(s,min(t,400),h)])
print(pd.DataFrame(rows,columns='group,picks,sessions,n,average,2000-12,2013-26,middle share,up 40%+,down 20%+'.split(',')).round(1).to_csv(index=False))
