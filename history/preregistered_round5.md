# Round 5, written down BEFORE testing (2026-12-12): is the selloff bounce luck?

No new idea is searched for. The existing rule is applied UNCHANGED to markets never used in rounds 1-4.
Rule at a market's close: 3+ down closes in a row | RSI(2) < 10 | down 2%+ today.
(The VIX part is dropped: it is US-specific.)  Outcome: that market's next open vs this close.

Markets (independent of SPY/DIA, which were used before):
- Foreign indexes: ^N225 (Japan), ^GDAXI (Germany), ^FTSE (UK), ^HSI (Hong Kong), ^STOXX50E (Europe), ^AXJO (Australia)
- US sector ETFs: XLK, XLF, XLE, XLV, XLY, XLP, XLI, XLU, XLB
Data cleaning fixed in advance: drop days where the open equals the prior close exactly (no real open printed).
Use all available years since 2000.

Verdict, fixed in advance:
- NOT LUCK if the up-rate beats that market's normal overnight up-rate in at least 11 of the 15 markets
  (sign test p < 0.06) AND the pooled result is significant (p < 0.01).
- LUCK / US-only otherwise.
