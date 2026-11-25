"""Read-only: where does each history spill end, and what lies to its right?"""
import os, gspread
from gspread.utils import rowcol_to_a1
sh = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON']).open_by_key(os.environ['SHEET_ID'])
for tab, col in [('ALL NSE STOCKS', 14), ('HIGH', 10), ('low', 10), ('Volume NSE STOCKS', 7)]:
    ws = sh.worksheet(tab)
    for r in (2, 3, 4, 2001):
        f = ws.row_values(r, value_render_option='FORMULA')
        v = ws.row_values(r)
        filled = [i + 1 for i, x in enumerate(f) if str(x) != '']
        after = [i for i in filled if i > col]
        # contiguous spill = values right after the target column until first empty
        k = col
        while k < len(v) and str(v[k]) != '': k += 1
        print(f'{tab} row{r}: spill {rowcol_to_a1(r, col)}..{rowcol_to_a1(r, k)} ({k - col + 1} cells); formula cells right of target: {[rowcol_to_a1(r, i) for i in after][:8]}')
        print('    formulas there:', [str(f[i - 1])[:90] for i in after][:4])
