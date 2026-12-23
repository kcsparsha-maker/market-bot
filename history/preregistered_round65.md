# Round 65 — $300 dip-buy call spreads on 34 tickers at real end-of-day prices (written 2026-12-13, before results)

Why: the dip-buy rule is the one price-action edge that passed (round 26). Round 35 tried spreads on SPY/QQQ only
(+7..20%/trade, small n). Here: all 34 dip-buy tickers, sized to a $300 budget, and the exit Brandon described
(hold toward expiration) vs the dip-buy exit. Needs Robinhood Level 3 (spreads) - information for later.

Signal: adjusted close above its 200-day average and RSI(2) < 5 (round 26 rule), 2020-01-02 .. 2026-11-10.
Enter at that close. Expiration: first 21-45 days out (third-Friday monthly preferred).
Strikes: long K1 = listed strike nearest the close (raw price). Short K2 = strike nearest K1 + 1.5% of the price; if
the natural debit (K1 ask - K2 bid) > $3.00, step K2 down one listed strike at a time until debit <= $3.00 (skip if
impossible or debit <= 0). Fee $0.03/contract/side ignored vs $0.65+... (Robinhood: no per-contract commission;
regulatory fees ~ $0.03 -> 0.06 per spread per side, included).
Exits (return = exit value / debit - 1, per spread):
 X1 (PRIMARY): first close above the 5-day average (the dip-buy exit), natural fills (K1 bid - K2 ask).
 X3 (PRIMARY): hold; exit at the first close where the natural value >= 80% of the width, else at the close 2 trading
    days before expiration (natural fills).
 X2 (info): X1 at mid prices (what a patient limit order might get).
Baseline: 120 random days per ticker group (any day above its 200-day average), same strike/exit rules.
PASS (each of X1, X3; BH over the 2): mean > 0, one-sided p < 0.05 clustered by entry date, mean > 0 in 2020-22 and
2023-26, and mean above the random-entry mean.
Account (info): $300, one spread at a time, all money in each spread (whole spreads), signals while busy skipped.

## Results (2026-12-13)
422 signal trades on 32 tickers (avg debit $149, avg width $2.26). X1 natural -48.0% (win 18%), X3 -61.2%, X2 mid -19.0%;
random entries -42.6% / -42.1% / -13.9%. Both PRIMARY FAILED (p 1.00), $300 account wiped out.
Checks after the verdict (code issues): returns clipped at -100% (a spread you can let expire) and 6 split-affected
trades dropped -> all: X1 -39.7%, X3 -41.1%, mid -18.4%. SPY/QQQ/IWM/DIA only (n99): X1 -10.2%, X3 -6.2%, mid -1.5%;
SPY X1 -0.2% (win 68%), QQQ -1.0% (mid +10.2%, n19). Other 30 tickers -49% (thin option markets: the bid/ask is a
large share of a $1-2 spread). The open trades at the end were scored at the 2026-12-11 quotes.
Conclusion: under $300 the spread's bid/ask cost eats the dip-buy edge; only SPY/QQQ come close to breakeven.
