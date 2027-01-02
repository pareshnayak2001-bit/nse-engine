"""NSE+BSE merged daily panel keyed by company (ISIN chain / BSE code)."""
import glob,os,time,numpy as np,pandas as pd,sys
from concurrent.futures import ProcessPoolExecutor
L='/root/lab'
def rb(f):
    x=pd.read_csv(f,dtype={'SC_CODE':str,'ISIN_CODE':str,'SC_GROUP':str,'SC_NAME':str});x['date']=pd.Timestamp(os.path.basename(f)[:8])
    return x.rename(columns={'NO_OF_SHRS':'Q','NET_TURNOV':'V','NO_TRADES':'N','ISIN_CODE':'ISIN'})[['date','SC_CODE','ISIN','SC_GROUP','OPEN','HIGH','LOW','CLOSE','Q','V','N']]
def rn(f):
    x=pd.read_csv(f,dtype={'SYMBOL':str,'ISIN':str});x['date']=pd.Timestamp(os.path.basename(f)[:8])
    return x.rename(columns={'TOTTRDQTY':'Q','TOTTRDVAL':'V'})[['date','SYMBOL','ISIN','OPEN','HIGH','LOW','CLOSE','Q','V']]
if __name__=='__main__':
    t=time.time()
    with ProcessPoolExecutor(4) as ex:
        B=pd.concat(list(ex.map(rb,sorted(glob.glob(L+'/bse/*.gz')),chunksize=40)),ignore_index=True)
        N=pd.concat(list(ex.map(rn,sorted(glob.glob(L+'/raw/*.gz')),chunksize=40)),ignore_index=True)
    print(len(B),len(N),B.SC_GROUP.value_counts().head(20).to_dict(),f'{time.time()-t:.0f}',flush=True)
    B=B[~B.SC_GROUP.isin(['M','MT','MS'])]         # SME boards out
    # union-find over BSE code, NSE symbol, ISIN
    par={}
    def fd(a):
        while par.setdefault(a,a)!=a:par[a]=par[par[a]];a=par[a]
        return a
    b=B[['SC_CODE','ISIN']].dropna().drop_duplicates();b=b[b.ISIN.str.startswith('INE')]
    n=N[['SYMBOL','ISIN']].dropna().drop_duplicates();n=n[n.ISIN.str.startswith('INE')]
    # join on company part of ISIN + security type (INE664D|01) so face-value splits keep the chain
    for c,i in zip(b.SC_CODE,b.ISIN):
        x,y=fd('B'+c),fd('I'+i[:9]); par[x]=y
    for c,i in zip(n.SYMBOL,n.ISIN):
        x,y=fd('N'+c),fd('I'+i[:9]); par[x]=y
    sys.path.insert(0,'/home/user/nse-engine');import core
    c=core.cfg();c['data']['path']=L;SC=core.symbol_changes(c)
    for r in SC.itertuples():
        if 'N'+r.old in par and 'N'+r.new in par:
            x,y=fd('N'+r.old),fd('N'+r.new)
            if x!=y:par[x]=y
    B['k']=B.SC_CODE.map({s:fd('B'+s) for s in B.SC_CODE.unique()});N['k']=N.SYMBOL.map({s:fd('N'+s) for s in N.SYMBOL.unique()})
    ks=np.array(sorted(set(B.k)|set(N.k)));ds=np.sort(np.union1d(B.date.unique(),N.date.unique()))
    print('companies',len(ks),'days',len(ds),flush=True)
    def grid(X,cols):
        X=X.sort_values('V').drop_duplicates(['date','k'],keep='last')
        di=np.searchsorted(ds,X.date.values);ki=np.searchsorted(ks,X.k.values.astype(ks.dtype));o={}
        for q in cols:
            a=np.full((len(ds),len(ks)),np.nan,'float32' if q!='V' else 'float64');a[di,ki]=pd.to_numeric(X[q],errors='coerce');o[q]=a
        return o
    b=grid(B,['OPEN','HIGH','LOW','CLOSE','Q','V','N']);n=grid(N,['OPEN','HIGH','LOW','CLOSE','Q','V'])
    for o in(b,n):
        bad=~(o['V']>0)
        for q in o:o[q][bad]=np.nan
    vb=np.nan_to_num(b['V']);vn=np.nan_to_num(n['V']);V=vb+vn;Q=np.nan_to_num(b['Q'])+np.nan_to_num(n['Q'])
    un=vn>=vb; out={q:np.where(un,n[q],b[q]) for q in['OPEN','HIGH','LOW','CLOSE']}   # price of the busier exchange that day
    names=pd.concat([B.sort_values('date').groupby('k').SC_CODE.last(),N.sort_values('date').groupby('k').SYMBOL.last()],axis=1)
    names=names.reindex(ks);names.to_csv(L+'/names.csv')
    np.savez(L+'/tp.npz',d=ds,k=ks,O=out['OPEN'],H=out['HIGH'],L=out['LOW'],C=out['CLOSE'],V=V,Q=Q,vb=vb.astype('float32'),NT=b['N'])
    print('saved',f'{time.time()-t:.0f}')
