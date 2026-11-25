"""Read-only: print the layout of the tabs that hold GOOGLEFINANCE history spills."""
import os, gspread
sh = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON']).open_by_key(os.environ['SHEET_ID'])
print('TABS:', [ (w.title, w.row_count, w.col_count) for w in sh.worksheets()])
for tab, col in [('ALL NSE STOCKS', 'N'), ('HIGH', 'J'), ('low', 'J'), ('Volume NSE STOCKS', 'G')]:
    try: ws = sh.worksheet(tab)
    except gspread.WorksheetNotFound:
        print(f'== {tab}: NOT FOUND'); continue
    print(f'== {tab}: {ws.row_count} rows x {ws.col_count} cols')
    f = ws.get('A1:Z5', value_render_option='FORMULA')
    for i, r in enumerate(f, 1): print(f'  row{i} formulas:', [str(x)[:160] for x in r])
    v = ws.get('A1:Z4', value_render_option='FORMATTED_VALUE')
    for i, r in enumerate(v, 1): print(f'  row{i} values:', [str(x)[:25] for x in r][:26])
    colA = ws.col_values(1); print('  column A filled rows:', len(colA), 'last:', colA[-3:])
    # how far does the spill go on row 3? (values to the right of the target column)
    r3 = ws.row_values(3); print('  row3 length:', len(r3), 'tail:', r3[-3:])
    r4 = ws.row_values(4); print('  row4 length:', len(r4))
