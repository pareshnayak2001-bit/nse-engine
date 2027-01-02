"""The lab simulator with an extra cost per share and day (XC), made from ../lab/sim.py so the two cannot drift apart."""
import os; H_=os.path.dirname(os.path.abspath(__file__)); s=open(H_+'/../lab/sim.py').read()
s=s.replace('maxpos_age):','maxpos_age, XC):').replace('pr=pu[i]*x*(1-cs)','pr=pu[i]*x*(1-cs-XC[d,pj[i]])').replace('pr=pu[i]*fr*x*(1-cs)','pr=pu[i]*fr*x*(1-cs-XC[d,pj[i]])').replace('u=amt*(1-cs)/x','u=amt*(1-cs-XC[d,T[k]])/x')
assert s.count('XC[d')==4 and s.count('(1-cs)')==0; exec(compile(s.replace('cache=True,',''),'simx','exec'))
