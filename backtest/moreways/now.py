"""Signals of the last months and what the book would hold today (information only)."""
from evlib import *
S=(X>=.03)&T.T50; q,w=np.nonzero(S); k=q>=n-110; R=pd.DataFrame(dict(share=Z['S'][w[k]],seen=D[q[k]].date,jump=100*X[q[k],w[k]],since=[100*(Cf[-1,j]/Of[d+1,j]-1) if d+1<n else np.nan for d,j in zip(q[k],w[k])],days=n-1-q[k],exit_line=[bool(ST[d+1:,j].any()) for d,j in zip(q[k],w[k])])); R.to_csv('results/now.csv',index=False,float_format='%.1f'); print(R.round(1).to_string()); print('expo today',K['expo'][-1], 'per year',pd.Series(D[q].year).value_counts().sort_index().to_dict())
