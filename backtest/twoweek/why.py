"""What the company had told NSE in the 2-3 days up to the close of each winner's biggest day (last 25 windows, top 10 each). Reads saved NSE announcement files.
No random-share comparison: the NSE site stopped answering. For scale: 4 results a year x 3 trading days = about 5% of days by chance."""
from base import *
import json,collections,re
R=pd.read_csv('results/winners_last_year.csv',parse_dates=['best_day_date']); R=R[R['rank']<=10]; N=[]; Z=load(); ix={s:i for i,s in enumerate(Z['S'])}
for r in R.itertuples():
    d=r.best_day_date; j=json.load(open(f"{LAB}/ann/{r.symbol}_{d:%Y%m%d}.json")); j=[x for x in j if pd.Timestamp(x['sort_date'])<=d+pd.Timedelta(hours=15.5)]
    t=' || '.join(((x.get('desc') or '')+': '+(x.get('attchmntText') or '')) for x in j).lower(); k='No price-moving filing'
    if re.search(r'financial result|unaudited|audited fin|investor presentation|earnings call',t): k='Quarterly results or investor call'
    elif re.search(r'bagging|award of order|receipt of order|wins contract|bags|secures|letter of award|new order',t): k='New order'
    elif re.search(r'acquisition(?! of share.*takeover)|open offer|merger|demerger|amalgam|slump sale',t.replace('substantial acquisition','')): k='Deal, merger or open offer'
    elif re.search(r'preferential|qualified inst|fund rais|warrants|issue of securities',t): k='Fund raising'
    elif re.search(r'usfda|product launch|patent|press release|agreements',t): k='Other company news'
    i=int(np.searchsorted(Z['D'].values,np.datetime64(d))); s=ix[r.symbol]; pc=Z['C'][i-1,s]; gap=Z['O'][i,s]/pc-1
    N.append((r.symbol,d.date(),round(r.gain,3),round(r.best_day,3),round(gap,3),k,(t[:160])))
N=pd.DataFrame(N,columns='symbol,biggest_day,two_week_gain,biggest_day_gain,opening_gap,news,filings'.split(',')); N.to_csv('results/why.csv',index=False)
print(len(N)); print(N.news.value_counts(normalize=True).mul(100).round(0)); print('share of gain from biggest day, median',(N.biggest_day_gain/N.two_week_gain).median(),'gap median',N.opening_gap.median())
W=pd.read_csv(LAB+'/winners_all.csv'); W=W[W.start>='2016']; x=W.best_day/W.gain; print('2016+: median share of gain in one day',x.median(),'above 200d',(W.above_200d>0).mean(),'up in yr',(W.r252>0).mean(),'within 10% of high',(W.below_high>-.1).mean(),'down 30%+ from high',(W.below_high<-.3).mean(),'median prior month',W.r21.median(),'quiet vol',(W.volume5<1).mean())
