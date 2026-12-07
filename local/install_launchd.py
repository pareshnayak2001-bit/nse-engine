#!/usr/bin/env python3
"""Install (or remove with --remove) the launchd jobs that run the engine on this Mac. Times are the Mac's clock (IST)."""
import os, sys, plistlib, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LA = os.path.expanduser('~/Library/LaunchAgents'); WK = [1, 2, 3, 4, 5]; ALL = list(range(7))
def t(h, m, days): return [{'Hour': h, 'Minute': m, 'Weekday': d} for d in days]
JOBS = {
  'engine':         sum([t(18, 53, WK), t(20, 37, WK), t(21, 11, WK), t(22, 20, WK)], []),
  'engine_sat':     t(10, 7, [6]),
  'news':           sum([t(h, m, ALL) for h, m in [(8, 31), (8, 59), (9, 33), (9, 53), (10, 23), (10, 53), (11, 23),
                                                    (18, 31), (18, 59), (19, 23), (19, 39), (19, 53), (20, 23), (20, 53), (21, 23)]], []),
  'intraday':       t(11, 33, WK) + t(14, 27, WK),
  'collector':      sum([t(h, 50, ALL) for h in [5, 8, 11, 14, 17, 23]], []),
  'collector_news': t(20, 10, ALL),
  'collector_fast': sum([t(h, 20, WK) for h in range(9, 16)], []),
  'guidance':       t(22, 47, ALL),
  'smart_money':    t(9, 17, [0]),
}
def label(j): return f'com.nse-engine.{j}'
def unload(p): subprocess.run(['launchctl', 'unload', p], capture_output=True)
os.makedirs(LA, exist_ok=True)
for j, cal in list(JOBS.items()) + [('awake', None)]:
    p = os.path.join(LA, label(j) + '.plist'); unload(p)
    if '--remove' in sys.argv:
        if os.path.exists(p): os.remove(p)
        continue
    d = {'Label': label(j), 'StandardOutPath': '/tmp/nse-engine-launchd.log', 'StandardErrorPath': '/tmp/nse-engine-launchd.log'}
    if cal is None:   # keep the Mac from idle-sleeping (lid must stay open)
        d.update(ProgramArguments=['/usr/bin/caffeinate', '-ims'], RunAtLoad=True, KeepAlive=True)
    else:
        d.update(ProgramArguments=['/bin/bash', os.path.join(ROOT, 'local', 'run_job.sh'), j], StartCalendarInterval=cal)
    plistlib.dump(d, open(p, 'wb')); subprocess.run(['launchctl', 'load', p], check=True)
    print('loaded', label(j))
print('removed all' if '--remove' in sys.argv else 'done')
