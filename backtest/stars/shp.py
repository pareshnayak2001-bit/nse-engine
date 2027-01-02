"""Star investors' published holdings, point in time. Reads $SHP (holders.jsonl from getshp.py); H[(sym)] = list of (known date, quarter, {who: pct}, {who: shares})."""
import json,re,os,sys,datetime as dt,numpy as np,pandas as pd,yaml
E=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'); SHP=os.environ.get('SHP','/home/user/w/shp/holders.jsonl')
INV={k:re.compile(v,re.I) for k,v in yaml.safe_load(open(E+'/config.yaml'))['smart_money']['investors'].items()}
PROM=re.compile(r'SharesHeldByIndividualsOrHUF|^IndividualsOrH|IndianShareholders|OtherForeignShareholders|CentralGovernmentOrState|IndianFinancialInstitutionsOrBanks|^Individuals(NonResident|OrForeign)|ForeignPromoter|^Government$|PromoterAndPromoter',re.I)
NOTP=re.compile(r'InvestorEducation|MutualFund|Insurance|^Banks|ProvidentFund|Clearing',re.I)
INDIV=re.compile(r'Individual|NonResidentIndian|Director|KeyManagerial|RelativesOf|Hindu|OtherNonInst|BodiesCorporate|NBFC|Alternat|ForeignNational',re.I)
def rows(path=SHP):
    for l in open(path):
        x=json.loads(l)
        if not x['ok'] or not x['h']: continue
        m=max(h[2] for h in x['h']); f=1. if m>1.0001 else 100.
        q=pd.Timestamp(x['q']); b=pd.Timestamp(x['b']); s=re.search(r'_(\d{2})(\d{2})(20\d{2})\d{6}',x['u'])
        if s:
            try: st=pd.Timestamp(int(s[3]),int(s[2]),int(s[1]),23); b=min(b,max(st,q+pd.Timedelta(days=21)))   # a re-loaded old filing: the file's own stamp, never before the 21-day deadline
            except ValueError: pass
        yield x['s'],q,b,[(c,n,v*f,float(z) if str(z).replace('.','').isdigit() else np.nan) for c,n,v,z in x['h']]
def who(n):
    for k,r in INV.items():
        if r.search(n): return k
