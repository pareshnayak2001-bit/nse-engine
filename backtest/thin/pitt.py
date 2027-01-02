import sys,glob,pickle;sys.path.insert(0,'/mnt/project-files/stock-research/tools');sys.path.insert(0,'/mnt/project-files/stock-backtest')
import scr,re
from pit import one
from concurrent.futures import ProcessPoolExecutor
def two(f):
    o=one(f)
    if o and 'err' not in o:
        t=open(f,encoding='utf-8',errors='replace').read();m=re.search(r'Market Cap.*?<span class="number">([\d,\.]*)</span>',t,re.S);p=re.search(r'Current Price.*?<span class="number">([\d,\.]*)</span>',t,re.S)
        g=lambda x:float(x[1].replace(',','')) if x and x[1] else None
        o['mc']=g(m);o['px']=g(p)
    return o
if __name__=='__main__':
    fs=glob.glob('/root/w/pg/*.html')
    with ProcessPoolExecutor(4) as ex:R=[o for o in ex.map(two,fs,chunksize=20) if o]
    E=[o for o in R if 'err' in o];print(len(fs),len(R),'err',len(E),E[:2]);R=[o for o in R if 'err' not in o]
    for k in('sales','np','eps','eq','bor','cfo','roce','promoters'):
        n=sorted(len(o.get(k) or {}) for o in R);print(k,sum(x>0 for x in n),n[len(n)//2],end=' | ')
    print();pickle.dump({o['id']:o for o in R},open('/root/thin/pit.pkl','wb'));o=R[0];print({k:(v if not isinstance(v,dict) else list(v.items())[:2]+list(v.items())[-1:]) for k,v in o.items()})
