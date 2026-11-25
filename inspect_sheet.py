"""Read-only verification of the written history."""
import os, gspread
sh = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON']).open_by_key(os.environ['SHEET_ID'])
for tab, rng in [('ALL NSE STOCKS', 'A3:S4'), ('HIGH', 'A3:O4'), ('low', 'A3:O4'), ('Volume NSE STOCKS', 'A3:L4')]:
    ws = sh.worksheet(tab)
    print(tab, 'formulas', [str(x)[:40] for x in ws.get(rng, value_render_option='FORMULA')[0]])
    print(tab, 'values  ', ws.get(rng)[0])
ws = sh.worksheet('ALL NSE STOCKS'); print('ALL NSE MR3..MT3 formulas', ws.get('MR3:MT3', value_render_option='FORMULA'), 'values', ws.get('MR3:MT3'))
ws = sh.worksheet('Volume NSE STOCKS'); print('Vol HY3..IA3', ws.get('HY3:IA3'))
