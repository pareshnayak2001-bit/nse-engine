"""The paper book as the engine will trade it: the 10% one-day-fall sale at the next day's close instead of the next open."""
from step1 import *
import xsim; R=topk(score(101,400,20)); op=xsim.OP.copy()
for nm,o in(('next open',op),('next close',np.full_like(op,np.nan))):
    xsim.OP[:]=o; n=[run(R,q,S,LV,'live line + 10% one-day fall',full=True) for q in OFF]; print(nm,np.round(line([a[0] for a in n],np.mean([a[3] for a in n])/27),1))
n=[run(R,q,S,LV,full=True) for q in OFF]; print('same exit for all',np.round(line([a[0] for a in n],0),1))
