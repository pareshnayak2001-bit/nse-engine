"""Folders used by every script here: LAB = downloads and working files (about 2.3 GB, never committed), ENG = this repository."""
import os, sys
ENG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LAB = os.environ.get('LAB_DIR', os.path.join(os.path.expanduser('~'), 'lab')); os.makedirs(LAB, exist_ok=True)
for p in (os.path.join(ENG, 'backtest'), ENG):
    if p not in sys.path: sys.path.insert(0, p)
