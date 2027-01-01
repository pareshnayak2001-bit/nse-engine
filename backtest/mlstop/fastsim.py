"""lab/sim.py with real-life exits: an exit order waits while the share can't be sold (OK[d,j] False) and fills at FP[d,j]."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','lab'))
import inspect,numpy as np; from numba import njit; import sim
s=inspect.getsource(sim.simulate.py_func)
def rep(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
rep('@njit(cache=True,error_model=\'numpy\')\n','') if s.startswith('@njit') else None
rep('def simulate(C, ST,','def simfast(FP, OK, C, ST,')
rep('ps=np.zeros(M,np.int64)','ps=np.zeros(M,np.int64); want=np.zeros(M,np.bool_)')
rep('pl[fr_]=x; ps[fr_]=0','pl[fr_]=x; ps[fr_]=0; want[fr_]=False')
rep('if useST and ST[d,pj[i]] and pday[i]<cday[d]: sellit=True','''if useST and ST[d,pj[i]] and pday[i]<cday[d]: want[i]=True
                    if want[i] and OK[d,pj[i]] and pday[i]<cday[d]:
                        sellit=True
                        if FP[d,pj[i]]>0: x=FP[d,pj[i]]''')
ns=dict(np=np); exec(s,ns); simfast=njit(error_model='numpy')(ns['simfast'])
