# Thinly traded shares like Benares Hotels (2 Jan 2027, research only)

Verdict: **lost. No live change.** Thin shares gain more on paper, but the spread, the yearly falls and the locked days take it back, and "good business" did not rescue them. Rules were fixed first in RULES.md; the pass mark (beat MID 10 in both halves after costs) was not met by any version.

All BSE + NSE main-board shares 2010 to 1 Jan 2027, 6,258 companies, 1,770 no longer trading included, both exchanges' trading added. Splits adjusted, dividends left out.

| Traded a day (60-day median) | Average 12-month gain on paper | Middle share | 20 at random, Rs 5 lakh book, after costs and tax | Worst fall |
|---|---|---|---|---|
| under Rs 1 lakh | 36.6% | 5.4% | 13.0%/yr | -54% |
| Rs 1-10 lakh (Benares) | 29.2% | 3.4% | 9.1%/yr | -71% |
| Rs 10 lakh-1 Cr | 23.3% | 2.5% | 10.4%/yr | -71% |

- The average is made by a few shares that doubled. Under Rs 1 lakh a day, 66% of the doublers' gain came on days locked at the upper limit, when nobody could buy; 25% at Rs 1-10 lakh.
- Best thin version: MID 10's picking and gold rules on shares trading Rs 10 lakh-1 Cr, 20 shares, monthly: 23.5%/yr (17.6 / 30.7). MID 10 copy, same program years: 28.7 (19.9 / 39.6), worst fall -28. At Rs 1-10 lakh: 11.9.
- Good business (ROCE 20%+, debt/equity under 0.5, profit +10%/yr, cash positive), Jul 2016 on, random half of the companies (1,487 looked up): 20 at random 9.6%/yr, worst fall -61; with momentum 10.9, -40; ordinary thin shares 8.2. MID 10 copy 29.8, NIFTY 500 12.5 (to 4 Dec, before tax).
- Few shares issued (under 25 lakh; Benares 13 lakh): inside equal trading groups no lead (t 1.2 and -1.1). The lead over all shares together (t 2.7) is the thin-trading effect.
- Selling in a fall (10% of each day's trading, Mar 2020): Rs 5 lakh of one share took 9 sessions at Rs 1-10 lakh a day and 91 under Rs 1 lakh.
- Benares Hotels (BSE 509438, now also NSE): 22.6%/yr since Jan 2012, but nearly all of it in 2021-23 (1,283 to 8,961); 3.5%/yr since Jan 2024; worst fall -54%. Trades about Rs 9 lakh a day (last 60 sessions).

Limits: half spread = larger of an estimate from daily prices (Abdi-Ranaldo) and a minimum per group (4 / 2 / 1 / 0.4 / 0.15% full spread). The minimums are our assumption, added after the estimate gave 0 for many shares and before any book was run with them; halving the spread lifts the quarterly best version from 22.1 to 24.9, doubling cuts it to 16.8. Accounts exist for few vanished companies (65 of 122 in the sample), which flatters the good-business rows. Share counts are today's, rolled back for splits. 178 price lines that looked like two companies mixed were left out. The market-rule version leaves out the weekly SuperTrend exit. GROWTH 10 was not rerun.

Run: `fbse.py`, lab `fetch.py`, `fetchbc.py`, `panel.py` (also saving its split factors to nsef.npz), `tpanel.py`, `tfeat.py`, lab `feats.py`, then `t1.py` to `t6.py`; `fscr.py` + `pitt.py` before `t3.py`.
