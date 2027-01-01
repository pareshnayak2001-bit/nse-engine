import pandas as pd,sys
from openpyxl import Workbook; from openpyxl.styles import Font,PatternFill,Alignment; from openpyxl.formatting.rule import ColorScaleRule; from openpyxl.utils import get_column_letter as L
W=pd.read_csv('results/winners_last_year.csv'); Y=pd.read_csv('results/why.csv'); Y['k']=Y.symbol+Y.biggest_day; m=dict(zip(Y.k,Y.news)); W['news']=[m.get(a+b,'not checked (rank 11-20)') for a,b in zip(W.symbol,W.best_day_date)]
T=pd.read_csv('results/turns.csv'); P=pd.read_csv('results/patbook.csv'); M=pd.read_csv('results/money.csv'); wb=Workbook(); H=PatternFill('solid',fgColor='1F3A5F')
def put(n,note,df,w,pct=(),col=(),low=()):
    s=wb.create_sheet(n); s['A1']=note; s['A1'].alignment=Alignment(wrap_text=True,vertical='top'); s.merge_cells(start_row=1,start_column=1,end_row=1,end_column=len(df.columns)); s.row_dimensions[1].height=64
    s.append(list(df.columns))
    for r in df.itertuples(index=False): s.append([None if x!=x else x for x in r])
    for c in s[2]: c.font=Font(bold=True,color='FFFFFF'); c.fill=H; c.alignment=Alignment(wrap_text=True,vertical='center')
    for i,c in enumerate(df.columns,1):
        s.column_dimensions[L(i)].width=w[i-1]; rg=f'{L(i)}3:{L(i)}{len(df)+2}'
        for (q,) in s[rg]: 
            if c in pct: q.number_format='0.0%' if abs(df[c]).max()<.5 and 'average' in c else '0%'
            elif df[c].dtype==float: q.number_format='0.0'
        if c in col: s.conditional_formatting.add(rg,ColorScaleRule(start_type='percentile',start_value=5,start_color='F8A5A5',mid_type='num',mid_value=0,mid_color='FFFFFF',end_type='percentile',end_value=95,end_color='8FD19E') if df[c].min()<0 else ColorScaleRule(start_type='min',start_color='FFFFFF',end_type='max',end_color='8FD19E'))
    s.freeze_panes='B3'; s.auto_filter.ref=f'A2:{L(len(df.columns))}{len(df)+2}'
a=W[['start','end','rank','symbol','gain','gain_from_next_open','best_day','best_day_date','news','r21','r252','below_high']].sort_values(['start','rank'],ascending=[False,True]); a.columns=['Seen at close of','Sold at close of','Rank','Share','Two-week gain','Gain if bought next open','Biggest single day','Date of that day','News filed with NSE before that close','Month before','Year before','Below 52-week high']
put('Winners last 12 months','Top 20 gainers of every two-week window (10 trading days) from mid-December 2025 to 1 January 2027. Shares trading about Rs 5 crore a day or more, Rs 20+, one year of history. A new listing with under a year of prices is not included.',a,[13,13,7,14,10,11,10,13,34,10,10,11],pct=('Two-week gain','Gain if bought next open','Biggest single day','Month before','Year before','Below 52-week high'),col=('Two-week gain','Month before','Year before','Below 52-week high'))
b=T[['pattern','signals','net_vs_avg10','net21','net63','win20','lose10','up','recall']]; b.columns=['Turning-point pattern','Signals 2005-2026','Against average share, 2 weeks','Against average share, 1 month','Against average share, 3 months','Became a 20%+ winner','Fell 10%+','Ended higher after costs','Two-week winners that showed it near their low']
s=b.columns[2:5]; b=b.rename(columns={k:k.replace('Against average share','Lead over average share') for k in s}); c=[x for x in b.columns if 'Lead' in x]
put('Buying the reversal','Every signal counted, failures too. Bought at the next open. Lead is after 0.6% round-trip cost, so a pattern that is no better than picking any share shows -0.6%.',b.sort_values(c[1],ascending=False),[62,12,14,14,14,13,11,13,18],pct=list(b.columns[2:]),col=c)
p=P.sort_values('all',ascending=False).copy(); p.columns=['Pattern traded as a 10-share book','Exit','% a year 2005-2026','2005-2015','2016-2026','Worst fall %','Trades a year','Winning trades %']
put('Reversal books','Ten slots, after costs and tax. "stop + run" = sell after a close under the turning low, otherwise let it run while above the 20-day average, up to 3 months. MID 10 in the same years made 26.0% with a worst fall of -33%.',p,[62,14,12,11,11,11,11,11],col=('% a year 2005-2026','2005-2015','2016-2026'))
q=M[['rule','N','market','all','h1','h2','fall']].sort_values('all',ascending=False); q.columns=['Rule, list renewed every 2 weeks','Shares held','Live gold/market rule on','% a year 2005-2026','2005-2015','2016-2026','Worst fall %']
put('Ranking rules','After costs and tax, average of 5 start days. Perfect foresight is shown only for scale; nobody can trade it.',q,[66,10,12,13,11,11,11])
del wb['Sheet']; wb.save(sys.argv[1])
