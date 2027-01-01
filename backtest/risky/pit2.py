import sys,os,glob,json,re,calendar,pickle,datetime as dt
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,'/home/user/bt/w');import scr
M={m:i for i,m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),1)}
def pd_(h):
    m=re.match(r'([A-Z][a-z]{2}) (\d{4})',h)
    if not m or m[1] not in M:return None
    y,k=int(m[2]),M[m[1]];return dt.date(y,k,calendar.monthrange(y,k)[1])
def col(rows,heads,*names):
    for n in names:
        for k,v in rows.items():
            if k.startswith(n):
                out={}
                for h,x in zip(heads,v):
                    d=pd_(h)
                    if d and x is not None:out[d]=x
                return out
    return {}
def sh_tables(html):
    out={}
    for sec in('quarterly-shp','yearly-shp'):
        rows,h=scr._table(html,sec)
        for n in('promoters','fiis','diis'):
            c=col(rows,h,n)
            for d,x in c.items():out.setdefault(n,{}).setdefault(d,x)
    return out
def one(f):
    s=os.path.basename(f)[:-5];t=open(f,encoding='utf-8',errors='replace').read();o={'id':s}
    try:
        for sec,ks in{'profit-loss':[('sales','sales','revenue'),('np','net profit'),('eps','eps in rs'),('opm','opm %','financing margin'),('pbt','profit before tax'),('oi','other income'),('int','interest')],'quarters':[('qs','sales','revenue'),('qp','net profit'),('qe','eps in rs'),('qm','opm %','financing margin'),('qpbt','profit before tax'),('qoi','other income'),('gnpa','gross npa'),('nnpa','net npa')],'balance-sheet':[('eq','equity capital'),('res','reserves'),('bor','borrowings','borrowing')],'cash-flow':[('cfo','cash from operating'),('fcf','free cash flow')],'ratios':[('roce','roce'),('roer','roe')]}.items():
            r,h=scr._table(t,sec)
            for k in ks:o[k[0]]=col(r,h,*k[1:])
        o.update(sh_tables(t));x=scr.full(t);o['ind']=x.get('ind') or '';o['ind_broad']=x.get('ind_broad') or '';o['half']=x.get('half');o['name']=x.get('name')
        return o if o['name'] else None
    except Exception as e:return {'id':s,'err':repr(e)}
if __name__=='__main__':
    fs=glob.glob('/none/*')+glob.glob('/home/user/bt/pgd/*.html')
    with ProcessPoolExecutor() as ex:R=[o for o in ex.map(one,fs,chunksize=20) if o]
    print(len(R),'err',[o for o in R if 'err' in o][:3]);R=[o for o in R if 'err' not in o]
    for k in('sales','np','eps','eq','cfo','roce','fcf','qs','promoters','fiis'):
        n=[len(o.get(k) or {}) for o in R];print(k,sum(1 for x in n if x),sorted(n)[len(n)//2],end=' | ')
    print();pickle.dump({o['id']:o for o in R},open('pit.pkl','wb'));print(next(o for o in R if o['id']=='PGIL'))
