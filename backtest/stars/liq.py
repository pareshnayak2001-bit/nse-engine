import glob,pandas as pd,sys,collections
from concurrent.futures import ProcessPoolExecutor
def f(p): x=pd.read_csv(p,usecols=['SYMBOL','TOTTRDVAL'],dtype={'SYMBOL':str}); return list(x.SYMBOL[x.TOTTRDVAL>=1e7])
if __name__=='__main__':
    fs=[p for p in sorted(glob.glob('/home/user/lab/raw/*.gz')) if p.split('/')[-1]>='2018']
    c=collections.Counter()
    with ProcessPoolExecutor(3) as ex:
        for l in ex.map(f,fs,chunksize=50): c.update(l)
    s={k for k,v in c.items() if v>=20}
    sys.path.insert(0,'/home/user/nse-engine'); import core
    k=core.cfg(); k['data']['path']='/home/user/lab'; SC=core.symbol_changes(k); 
    for _ in range(4):
        for r in SC.itertuples():
            if r.old in s or r.new in s: s|={r.old,r.new}
    open('shp/liq.txt','w').write('\n'.join(sorted(s))); print(len(c),len(s))
