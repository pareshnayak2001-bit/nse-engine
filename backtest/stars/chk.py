from copy_test import *
sc=[j for j in FL if any(x[2] for x in FL[j])]; raw=P['RAW']; a=Cf[1:]/Cf[:-1]-1
print('star-held shares',len(sc)); b=[]
pr=pd.DataFrame(raw).ffill(limit=5).to_numpy()
for j in sc:
    r=raw[1:,j]/pr[:-1,j]-1; 
    for d in np.nonzero((r<-.28)|(a[:,j]>.45))[0]:
        if dates[d+1]>=pd.Timestamp('2018-07-01'): b.append((syms[j],str(dates[d+1].date()),round(r[d],2),round(a[d,j],2)))
ls=pd.concat([pd.read_csv(p) for p in __import__('glob').glob(LAB+'/bc/*.csv')]).drop_duplicates(['symbol','ex_date']); ok=set(zip(ls.symbol.astype(str),ls.ex_date.astype(str).str[:10]))
b=[x for x in b if (x[0],x[1]) not in ok]; print(len(b)); print(b)
d=DA[-1]; print('Mukul now',[(syms[j],HD[d][j][2]['Mukul Agrawal']) for j in held(d,'Mukul Agrawal')]); print('Akash now',[syms[j] for j in held(d,'Akash Bhanshali')]); d=I('2020-07-01'); d=min(DA,key=lambda x:abs(x-d)); print('Akash 2020',[syms[j] for j in held(d,'Akash Bhanshali')]); print('Mukul 2020',[syms[j] for j in held(d,'Mukul Agrawal')])
