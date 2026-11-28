import os, gspread
gc = gspread.service_account(filename=os.environ['GOOGLE_SA_JSON'])
sh = gc.open_by_key('1NXK31x8q3ARKWlzmGXljYPsQCxQr9mMts3IxyU33Dzc'); print('TITLE', sh.title)
for ws in sh.worksheets():
    print(f'\n== [{ws.title}] gid={ws.id} {ws.row_count}x{ws.col_count}')
    v = ws.get_values('A1:Z12', value_render_option='FORMULA')
    for i, row in enumerate(v): print(i, repr([str(x)[:160] for x in row]))
# 1795879361
# 1795879447
