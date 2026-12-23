# 1000-day walk-forward test: 1000 opens (2022-12-02 to 2026-12-11)

S&P 500 closed above its 9:30 open on 54.0% of days.

## Direction: confident days only (unsure on the rest)

| Model | Confident days | Per week | Right (close) | Right (11:30) | Luck? | Unsure days' hit rate |
|:--|--:|--:|--:|--:|--:|--:|
| Bot as it was (no ICT, no news) | 390 | 1.9 | **51.3%** | 50.0% | 61% | 51.8% |
| ICT only | 369 | 1.8 | **53.9%** | 51.5% | 13% | 48.5% |
| Bot + ICT + RSI(2) | 386 | 1.9 | **50.0%** | 47.7% | 100% | 52.0% |
| Bot + ICT + RSI(2) + news/forex | 379 | 1.9 | **50.9%** | 49.1% | 72% | 52.2% |
| Best previous model (learning, no news) | 372 | 1.9 | **51.3%** | 53.2% | 60% | 50.0% |
| Best model + news/forex (learning) | 374 | 1.9 | **50.8%** | 53.7% | 76% | 51.1% |

## ICT level idea on confident days

_Idea = "if it breaks [ICT level] in the called direction and holds 10 min, it continues to the next liquidity level." Entry on the 2nd 5-min close beyond, exit at target, on a close back through the level, or at 4 PM._

| Model | Ideas triggered | Reached target | Fake-outs | Avg per idea | Total | Avg R | Profit factor |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Bot as it was (no ICT, no news) | 77 | 29.9% | 53.2% | +0.003% | +0.2% | +0.40 | 1.02 |
| ICT only | 128 | 24.2% | 55.5% | +0.011% | +1.4% | +0.10 | 1.09 |
| Bot + ICT + RSI(2) | 90 | 23.3% | 54.4% | +0.017% | +1.5% | +0.21 | 1.13 |
| Bot + ICT + RSI(2) + news/forex | 91 | 23.1% | 53.8% | +0.022% | +2.0% | +0.23 | 1.17 |
| Best previous model (learning, no news) | 152 | 31.6% | 54.6% | +0.010% | +1.5% | -0.07 | 1.10 |
| Best model + news/forex (learning) | 151 | 34.4% | 52.3% | +0.018% | +2.7% | +0.07 | 1.18 |

**Same days, the level in the opposite direction (against the call):**

| Model | Triggered | Reached target | Avg per idea | Total |
|:--|--:|--:|--:|--:|
| Bot as it was (no ICT, no news) | 207 | 35.7% | -0.006% | -1.3% |
| ICT only | 194 | 35.6% | -0.010% | -2.0% |
| Bot + ICT + RSI(2) | 214 | 41.1% | +0.002% | +0.5% |
| Bot + ICT + RSI(2) + news/forex | 211 | 41.2% | -0.003% | -0.6% |
| Best previous model (learning, no news) | 164 | 34.1% | +0.006% | +1.1% |
| Best model + news/forex (learning) | 164 | 32.9% | -0.002% | -0.3% |

**Baselines (every day, both directions):**

| | Triggered | Reached target | Fake-outs | Avg per idea | Total | Profit factor |
|:--|--:|--:|--:|--:|--:|--:|
| ICT levels, no direction filter | 884 | 33.5% | 54.6% | -0.003% | -2.9% | 0.97 |
| Random levels (control) | 888 | 34.0% | 52.9% | +0.003% | +2.9% | 1.03 |

## Accuracy of confident calls by year

| Model | 2023 | 2024 | 2025 | 2026 |
|:--|--:|--:|--:|--:|
| Bot as it was (no ICT, no news) | 58.0% | 44.6% | 46.7% | 55.6% |
| ICT only | 54.9% | 52.9% | 42.3% | 66.0% |
| Bot + ICT + RSI(2) | 52.0% | 45.3% | 47.6% | 54.7% |
| Bot + ICT + RSI(2) + news/forex | 52.6% | 44.2% | 48.0% | 58.3% |
| Best previous model (learning, no news) | 48.0% | 40.0% | 51.8% | 60.0% |
| Best model + news/forex (learning) | 50.0% | 42.0% | 50.9% | 56.5% |

## Each confluence alone (1000 days)

| Confluence | Days | Right | Luck? |
|:--|--:|--:|--:|
| Gap size (fade big gaps) | 169 | 52.1% | 59% |
| Trend (20/50/200-day averages) | 1000 | 51.5% | 34% |
| Forex overnight (EUR/USD, USD/JPY) | 868 | 51.5% | 38% |
| ICT daily bias (prior candle) | 906 | 51.4% | 39% |
| Momentum (RSI-14, 5-day move) | 1000 | 51.1% | 49% |
| ICT Judas swing (London sweeps Asia) | 300 | 51.0% | 73% |
| ICT midnight open | 1000 | 51.0% | 53% |
| ICT market structure (1h break) | 1000 | 51.0% | 53% |
| Fear gauge (VIX) | 997 | 51.0% | 55% |
| Dollar / yields / yen | 1000 | 50.6% | 70% |
| RSI(2) mean reversion | 609 | 50.1% | 97% |
| ICT fair value gap draw | 902 | 49.0% | 55% |
| ICT premium / discount | 1000 | 47.7% | 15% |
| Overnight futures | 1000 | 47.6% | 13% |
| ICT SMT divergence (ES vs NQ) | 167 | 46.1% | 31% |
| 8:30 news reaction (dollar) | 148 | 45.9% | 32% |
| 8:30 news reaction (stocks) | 148 | 43.2% | 10% |

_Ran in 0 s. Costs/slippage not included._