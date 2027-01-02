# Copying star investors: rules written before any result (2 Jan 2027)

Question (PARESH): "can we test with these selected super players". Players = the 18 Indian names already on the Smart Money tab (config.yaml `smart_money.investors`).

**Data.** Every quarterly shareholding filing on NSE from March 2018 (first quarter with machine-readable files), all companies, later delisted ones included. Names of public holders of 1% or more. A holding counts only from the day its filing became public; buy at the close of the next session. Promoter-side holdings are left out. Stakes under 1% are never published, so "new" can mean "crossed 1%" and "gone" can mean "fell under 1%".

**Costs.** 0.3% a side for shares trading Rs 5 Cr+ a day, 0.6% for Rs 1-5 Cr, nothing bought under Rs 1 Cr a day. Indian capital-gains tax. Monthly rebalance, 25% band, average of 4 start days. Test from Aug 2018; halves Aug 2018-2022 and 2023-2026.

**Versions.**
1. Each investor alone: hold every share they are known to hold, equal money (up to 30, biggest stake value first).
2. Each investor alone: only NEW names, held until the exit is published.
3. All 18 together: all holdings; NEW names of the last 12 months; shares held by 2+ of them.
4. With our system: top 10 by the live momentum score among star-held shares (live exit, gold rule); MID 10 and GROWTH 10 with star-held names first; MID 10 and GROWTH 10 skipping names a star just sold.
5. No hindsight: each quarter rank every individual holder (not only the 18) by what their published holdings did over the past 2 years, copy the best 5 / 10 over the next quarter.
6. Events: average result 1, 3, 6, 12 months after a NEW / ADD / CUT / EXIT becomes public, against the average share of similar trading size on the same day.
7. What the disclosed holdings themselves did quarter to quarter without the publication delay (to judge claims such as "45% a year").

**Pass mark for real money.** Beats live MID 10 (and, for GROWTH versions, GROWTH 10) in the same test in BOTH halves with no deeper worst fall. For events: t of 3+ and positive in both halves.

**Known flaw that cannot be removed for 1-4:** the 18 are famous because they did well, so their past results are flattered. Version 5 is the fair one.
