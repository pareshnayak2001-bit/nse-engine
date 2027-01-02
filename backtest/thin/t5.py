"""MID 10 copy (lab code, NSE) over the same years."""
import r17_common
exec(open('run.py').read().replace("'2000-01-01'","'2011-12-01'"))
m=uni('mid');navs,x=pair(np.where(trend(m),live(m),np.nan))
for a,b in(('2012-01-01','2027-01-02'),('2012-01-01','2020-01-01'),('2020-01-01','2027-01-02'),('2016-07-01','2027-01-02'),('2016-07-01','2021-07-01'),('2021-07-01','2027-01-02')):print('MID 10 copy',a[:7],b[:7],round(100*np.mean([seg(n,a,b) for n in navs]),1))
print('worst fall',[round(100*((n[START:]/np.maximum.accumulate(n[START:]))-1).min(),1) for n in navs],x)
