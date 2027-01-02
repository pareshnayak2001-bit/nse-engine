# Adaptive ML Trailing Stop [BOSWaves] as the exit (1 Jan 2027, research only)

Verdict: no gain over the live weekly SuperTrend(10,3) Friday exit. Live rules unchanged.

- `mlstop.py` is a Python copy of the open-source Pine script (tradingview.com/script/2mgFal7W, MPL 2.0), published settings; `check.py` tests it against a slow second copy and for look-ahead. It was not compared with TradingView's own plotted values.
- The stop is smoothed so slowly that it sits very far below price (SANSERA 29 Dec 2026: close 5,266, stop 2,353), so it sells only about 2.6 MID 10 holdings a year, against 9.1 for SuperTrend. It behaves almost like having no exit. The nearest-neighbour ("AI") part changes nothing.
- `mid.py` MID 10 2000-2026, `growth.py` GROWTH 10 and the 50/50 mix 2017-2026, `fires.py` how often each exit sells. Numbers in `results/`.
- After costs and tax, delisted stocks included. SENSEX stands in for NIFTY before Sep 2007 (crash rule only). GROWTH 10: Screener results cover only part of the stock-days (share shown in results/growth.md), so its level is not comparable with earlier runs, only the gap between exits. Promoter filter, tax hold and results-gap exit are left out for every version.

Run: the lab steps in `../lab/README.md` up to `feats.py`, then `check.py`, `mid.py`, `fires.py`, `gfetch.py`, `growth.py`.

# Faster exits than Friday's close (1 Jan 2027, research only)

Verdict: no faster exit beat the live Friday check. Asked after TFCILTD and SBC crashed midweek. Live rules unchanged.

- `fast.py` (MID 10 2000-2026, and what shares did after each trigger), `fast_growth.py` (GROWTH 10 and the 50/50 mix 2017-2026), `fastsim.py` (the lab simulator with exits that wait while a share is locked at its lower limit). Results in `results/fast_mid.md`, `results/fast_growth.md`.
- Same data limits as above. GROWTH 10's live results-day exit is left out for every version. Lower-limit days are inferred from prices (close at the low and a 2/5/10/20% fall), not from order books.

# Closer exit lines (1 Jan 2027, research only)

Verdict: no closer line beat the live weekly SuperTrend(10,3) on the 50/50 mix; the closer the line, the lower the return. Live rules unchanged.

- `closesim.py`, `close.py` (MID 10 2000-2026), `close_growth.py` (GROWTH 10 and the mix 2017-2026). Results in `results/close_mid.md`, `results/close_growth.md`.
- MID 10 alone: a 20% trailing stop looked at on Fridays made 26.0 against 25.4, within luck (90% range -0.3 to +1.2), and it lost on the mix (34.7 against 35.6).
