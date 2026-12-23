# Backtest: 597 market opens (2024-07-29 to 2026-12-11)

Baseline: SPY closed above its open on 52.6% of days ("always bet up").

## Direction calls (open -> close)

| Version | Every-day accuracy | Confident calls | Confident accuracy | Profit if followed* | Chance it's luck |
|:--|--:|--:|--:|--:|--:|
| Bot as it is now (no ICT) | 49.7% (596) | 419 (70.3% of days) | 50.1% | -15.0% | 100% |
| Bot + ICT | 50.5% (596) | 344 (57.7% of days) | 52.0% | -16.2% | 48% |
| ICT only | 51.3% (596) | 395 (66.3% of days) | 53.4% | +18.9% | 19% |
| Bot + ICT + RSI(2) | 51.2% (596) | 321 (53.9% of days) | 53.0% | -7.4% | 32% |
| Bot, learning as it goes | 51.7% (596) | 109 (18.3% of days) | 49.5% | -7.2% | 100% |
| Bot + ICT + RSI(2), learning as it goes | 51.5% (596) | 252 (42.3% of days) | 51.6% | +7.6% | 66% |

_*Sum of open-to-close % moves on confident calls, no costs. 'Chance it's luck' = binomial p-value vs a coin flip._

## Morning session (open -> 11:30)

| Version | Every-day | Confident accuracy |
|:--|--:|--:|
| Bot as it is now (no ICT) | 49.2% | 47.9% (420) |
| Bot + ICT | 48.9% | 47.7% (344) |
| ICT only | 49.4% | 50.1% (395) |
| Bot + ICT + RSI(2) | 49.2% | 48.3% (321) |
| Bot, learning as it goes | 52.6% | 48.2% (110) |
| Bot + ICT + RSI(2), learning as it goes | 52.1% | 51.8% (253) |

## Stability (every-day accuracy, first half vs second half)

| Version | 1st half | 2nd half |
|:--|--:|--:|
| Bot as it is now (no ICT) | 50.5% | 48.8% |
| Bot + ICT | 46.5% | 54.5% |
| ICT only | 49.8% | 52.8% |
| Bot + ICT + RSI(2) | 47.5% | 54.8% |
| Bot, learning as it goes | 52.5% | 50.8% |
| Bot + ICT + RSI(2), learning as it goes | 47.8% | 55.2% |

## Each confluence on its own

| Confluence | Days it fired | Right (close) | Right (AM) | Luck? | Start weight -> learned |
|:--|--:|--:|--:|--:|--:|
| Gap size (fade big gaps) | 105 | 54.3% | 60.0% | 44% | +0.20 -> +0.26 |
| ICT daily bias (prior candle) | 535 | 53.3% | 50.1% | 14% | +0.30 -> +0.39 |
| ICT Judas swing (London sweeps Asia) | 194 | 52.1% | 54.1% | 62% | +0.20 -> +0.05 |
| ICT market structure (1h break) | 596 | 51.5% | 50.1% | 49% | +0.30 -> +0.36 |
| Fear gauge (VIX) | 594 | 51.2% | 50.8% | 59% | +0.20 -> +0.27 |
| Momentum (RSI-14, 5-day move) | 596 | 50.5% | 49.7% | 84% | +0.20 -> +0.06 |
| RSI(2) mean reversion | 349 | 50.4% | 52.3% | 91% | +0.20 -> +0.22 |
| Trend (20/50/200-day averages) | 596 | 50.3% | 49.9% | 90% | +0.40 -> -0.06 |
| ICT midnight open | 587 | 50.1% | 49.1% | 100% | +0.20 -> +0.02 |
| ICT premium / discount | 596 | 50.0% | 51.1% | 100% | +0.10 -> +0.41 |
| Dollar / yields / yen | 596 | 49.7% | 47.1% | 90% | +0.20 -> +0.15 |
| Overnight futures | 592 | 48.8% | 47.1% | 59% | +0.40 -> +0.16 |
| ICT fair value gap draw | 523 | 48.6% | 50.8% | 54% | +0.10 -> +0.02 |
| ICT SMT divergence (ES vs NQ) | 94 | 47.9% | 44.7% | 76% | +0.20 -> -0.01 |

## Level calls: "breaks and holds 10 min, then continues to target"

| Levels | Days | Breaks that held 10 min | Reached target | Fake-out (closed back) | Stalled |
|:--|--:|--:|--:|--:|--:|
| Without ICT levels | 54 | 58 | 81.0% (47) | 17.2% (10) | 1 |
| With ICT levels | 54 | 57 | 80.7% (46) | 17.5% (10) | 1 |
| Random levels (control) | 54 | 1189 | 78.1% (929) | 21.1% (251) | 9 |

_Ran in 6 s._