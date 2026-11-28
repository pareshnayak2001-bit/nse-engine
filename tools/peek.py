import os, gspread
gc = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON'])
sh = gc.open_by_key('1NXK31x8q3ARKWlzmGXljYPsQCxQr9mMts3IxyU33Dzc')
def show(rng, f='FORMULA', last=None):
    v = sh.values_get(rng, params={'valueRenderOption': f}).get('values', [])
    if last: v = [r for r in v if any(str(x).strip() for x in r)][-last:]
    print('\n--', rng, f, len(v))
    for i, row in enumerate(v): print(i, repr([str(x)[:200] for x in row]))
show("'VIX+Variance of DMA CHART'!A1:AD1"); show("'VIX+Variance of DMA CHART'!A1500:AD1501")
show("'VIX+Variance of DMA CHART'!A1:AD9027", 'FORMATTED_VALUE', last=35)
show("'DMA CHART'!A1:BE1"); show("'DMA CHART'!A1500:BE1500")
show("'DMA CHART'!A1:BE7177", 'FORMATTED_VALUE', last=3)
show("'ALL DATA'!A1:BA3"); show("'ALL DATA'!A1:BA4314", 'FORMATTED_VALUE', last=3)
