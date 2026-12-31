from common import *
print(HEAD)
for k in CH:
    n,t,g=go(k); o,y=stat(n,t,g); print(row(k,o),flush=True)
    n,t,g=go(k,gross=LEV[k]); o,_=stat(n,t,g); print(row(f'{k} borrowed x{LEV[k]}',o),flush=True)
    n,t,g=go(k,softday=True); o,_=stat(n,t,g); print(row(f'{k} (entry-day low ignored)',o),flush=True)
