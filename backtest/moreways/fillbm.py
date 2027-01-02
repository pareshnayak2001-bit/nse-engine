"""NSE's daily files miss most board-meeting notices for Mar-Dec 2022; fill from the board-meeting list saved in lab/bm."""
import sys,os,json,glob; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','twoweek')); from base import *; import core
Z=load(); D=Z['D']; c=core.cfg(); c['data']['path']=LAB; SC=core.symbol_changes(c); g={o:(n,pd.Timestamp(e)) for o,n,e in zip(SC.old,SC.new,SC.eff)}; S={s:i for i,s in enumerate(Z['S'])}; R=[]
for f in glob.glob(LAB+'/bm/22*.json'):
    for x in json.load(open(f)):
        if 'result' not in ((x['bm_purpose'] or '')+(x['bm_desc'] or '')).lower(): continue
        s=x['bm_symbol']; m=pd.Timestamp(x['bm_date']); t=pd.Timestamp(x['bm_timestamp']).normalize()
        for _ in range(3): s=g[s][0] if s in g and m<g[s][1] else s
        if s in S: R.append((np.searchsorted(D.values,np.datetime64(t)),S[s],np.searchsorted(D.values,np.datetime64(m))))
B=pd.read_pickle(LAB+'/board.pkl'); N=pd.DataFrame(R,columns=['d','j','md']); A=pd.concat([B,N]).astype(int).sort_values('d').drop_duplicates(['j','md'],keep='first'); A.to_pickle(LAB+'/board.pkl'); print(len(B),len(N),len(A))
