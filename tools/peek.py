import os, gspread
gc = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON'])
sh = gc.open_by_key('1NXK31x8q3ARKWlzmGXljYPsQCxQr9mMts3IxyU33Dzc')
def show(rng, f='FORMULA', last=None, keyA=False):
    v = sh.values_get(rng, params={'valueRenderOption': f}).get('values', [])
    if keyA: v = [r for r in v if r and str(r[0]).strip()]
    if last: v = v[-last:]
    print('\n--', rng, f, len(v))
    for i, row in enumerate(v): print(i, repr([str(x)[:300] for x in row]))
show("'VIX+Variance of DMA CHART'!A1:AA9027", 'FORMATTED_VALUE', last=6, keyA=True)
show("'DMA CHART'!AJ1500:BE1500")
show("'DMA CHART'!A1:AT7177", 'FORMATTED_VALUE', last=3, keyA=True)
show("'Variance of DMA CHART'!A1:Q1"); show("'Variance of DMA CHART'!A1500:Q1500")
show("'M FOREX'!A1:P4"); show("'M FOREX'!A1:P1000", 'FORMATTED_VALUE', last=3, keyA=True)
show("'ALL DATA'!A1:AK4314", 'FORMATTED_VALUE', last=3, keyA=True)
