"""Dev check on real data (branch only): breadth ledger, board, tight setups, ratings parse, verdicts. Writes nothing to sheets / Telegram."""
import os, sys, json, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import core, market_monitor as mm, patterns, tight_setups, fund_app, verdict
c = core.cfg(); core.setup_logging(c, 'dev')
M = mm.compute(c); mm.write_ledger(M)
print(M[[k for k in M.columns if k.startswith('led_')]].tail(12).to_string())
patterns.main(); tight_setups.main(); fund_app.main(); verdict.main()
out = 'dev_out'; os.makedirs(out, exist_ok=True)
for f in ['breadth_ledger.json', 'universe_board.csv', 'tight_setups.csv', 'tight_paper.json', 'fund_app.csv', 'verdicts.csv', 'eps_pe.csv', 'patterns.csv']:
    p = core.paper_path(f)
    if os.path.exists(p): shutil.copy(p, out)
