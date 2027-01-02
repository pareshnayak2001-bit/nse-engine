"""fastsim plus a trailing stop from the highest close since buying, and a log of every exit sale. TR=0 means no trailing stop.
CHK[d]: days the trailing stop is looked at. NX: sell at the next open (True) or at that close (False). Locked shares wait."""
import fastsim,numpy as np; from numba import njit
s=fastsim.s
def rep(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
rep('def simfast(FP, OK,','def simclose(O, OKO, TR, CHK, NX, LOG, FP, OK,')
rep('want=np.zeros(M,np.bool_)','want=np.zeros(M,np.bool_); nxt=np.zeros(M,np.bool_); pk=np.zeros(M); nl=0')
rep('want[fr_]=False','want[fr_]=False; nxt[fr_]=False; pk[fr_]=x')
rep('if useST and ST[d,pj[i]] and pday[i]<cday[d]: want[i]=True','''if useST and ST[d,pj[i]] and pday[i]<cday[d]: want[i]=True
                    if x>pk[i]: pk[i]=x
                    hit=TR>0 and CHK[d] and x<=pk[i]*(1-TR) and pday[i]<cday[d]
                    if hit and not NX: want[i]=True
                    if nxt[i] and OKO[d,pj[i]]:
                        sellit=True
                        if O[d,pj[i]]>0: x=O[d,pj[i]]
                    if hit and NX: nxt[i]=True''')
rep('if want[i] and OK[d,pj[i]] and pday[i]<cday[d]:','if (not sellit) and want[i] and OK[d,pj[i]] and pday[i]<cday[d]:')
rep('                if sellit:\n','''                if sellit:
                    if nl<LOG.shape[0] and ps[i]==0: LOG[nl,0]=d; LOG[nl,1]=pj[i]; LOG[nl,2]=x; nl+=1
''')
ns=dict(np=np); exec(s,ns); simclose=njit(error_model='numpy')(ns['simclose'])
