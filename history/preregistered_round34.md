# Round 34, written down BEFORE downloading the posts (2026-12-12): do Trump posts move SPY in a usable way?

Data: Trump tweets in office 2017-01-20..2021-01-08 (MarkHershey/CompleteTrumpTweetsArchive CSV; timezone to be
checked against the 2019-08-23 tariff tweets before any test) and Truth Social posts 2022+ (stilesdata.com CSV, UTC).
Market: SPX 5-minute (history/long), ET. Only posts with a market-relevant keyword class (case-insensitive, frozen):
- TRADE: tariff, china, chinese, trade deal, trade war, xi
- FED: fed, federal reserve, powell, interest rate, rates
- MARKET: stock market, dow, s&p, stocks, nasdaq
Eras: A = 2017-2020 (Twitter), B = 2025-01-20..2026-12-11 (Truth Social, second term). 2022-2024 reported only.

- R34-1 size: posts at 9:35-15:00 ET. |SPX move| over the 60 minutes after the post / ATR, vs the same clock-time
  60-minute window on days without a class post. Pass: ratio >= 1.15 with one-sided p < 0.01 in BOTH eras.
- R34-2 direction (tradeable): same posts; sign of the first 5 minutes after the post -> does the next 55 minutes
  continue that way? Pass: continuation (or reversal, whichever) > 55% with p < 0.05 in BOTH eras, same side.
- R34-3 overnight: class posts between 16:00 and 9:25 -> next open |gap| / ATR vs days without one.
  Pass: ratio >= 1.15, p < 0.01 in both eras.
A pass on size -> a "Trump post" warning in the bot (bigger moves, size only). A pass on direction -> live candidate.
