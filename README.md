# Market Levels Bot

Researches a ticker and gives you the levels to watch for the next open, with
if-then scenarios ("below 705.73 and holding = should stay down, targets 701.93 / 700.22").
Runs 24/7 and alerts you live when levels break, hold or fail.

## Commands (run from this folder)

```
python bot.py plan SPY NVDA     # game plan for the next open
python bot.py watch SPY         # live break/hold alerts only
python bot.py run               # 24/7 mode (tickers from config.json)
python bot.py recap             # grade today's plan
python bot.py stats             # the bot's track record
```

Reports are saved in `reports/`, alerts in `logs/alerts.log`, the track record in `history/`.

## What it looks at

| Area | Data |
|---|---|
| Price structure | prior-day high/low/close, overnight high/low, prior-day VWAP, 5-day volume profile (POC/VAH/VAL), 5-day high/low, 20/50/200 SMA, round numbers |
| Pivots | classic pivots R1/R2/S1/S2, Camarilla H3/H4/L3/L4 |
| Options | call wall, put wall, max pain, put/call OI, expected move from the ATM straddle |
| Macro / forex | ES/NQ/YM/RTY futures, VIX, DXY, 10Y yield, EUR/USD, USD/JPY, GBP/USD, crude, gold, BTC |
| News | Yahoo Finance + Google News (ticker, Fed/inflation/tariffs, forex), keyword sentiment |
| Calendar | ForexFactory economic calendar (CPI, NFP, FOMC, ECB, BoJ...) |
| History | 1-year stats: how often a prior-day high/low break held into the close, gap-fill rates |
| Options gamma | dealer gamma exposure (GEX), gamma flip, gamma magnet/accelerator strikes (`gamma.py`) |
| Market regime | distribution days, follow-through-day state, market-top risk score (`regime.py`) |
| Your risk | position sizer, trade journal, loss limits (2%/day, 3 losses → 24h break, 5%/week, 8%/month), weekly digest (`risk.py`) |

The gamma, regime and risk features are rebuilt from two skill repos
(tradermonty/claude-trading-skills and staskh/trading_skills) on free data, since the originals need
paid FMP or Interactive Brokers access. Tests: `python backtest_regime.py` (SPY 1999-2026) and
`python fetch_econ.py` then `python backtest_econ.py` (economic surprises vs the open-to-close move).
The regime test found it predicts **swing size, not direction**, and the site says exactly that.
Gamma can't be backtested (no free option-OI history), so the bot logs and grades it daily in
`history/gex_log.csv`.

### Tested setups and the confidence gate

`backtest_suite.py` and `backtest_round2.py` test ideas chosen in advance (`history/preregistered_round2.md`)
on early years and judge them on later, unseen years. Results that held up:

- **Day type** (choppy vs breakout-friendly): level breaks fail more after a wide day or with VIX above 20.
- **Selloff bounce (overnight), candidate:** after a short selloff, SPY opened higher the next morning
  ~63% of the time vs ~55% normally. The edge is close-to-open, not during the day.

Later rounds (each written down first in `history/preregistered_roundN.md`, results in `history/roundN_results.json`):

| What | Result | Where in the bot |
|---|---|---|
| Selloff tiers BASIC / GOOD / STRONG (SPY next open higher) | 63% / 67% / 70% vs 55.5%; replicated in 12 of 15 other markets | `signals.py`, alerts at the close |
| QQQ / IWM STRONG + walk-forward model ≥ 60% | ~69% vs ~55% | alert at the close |
| Month-end pension flow (SPY lags TLT by 1.7%+) | last 3 sessions up 70% | `monthend.py` |
| First-30-minute size forecast (8am) | corr 0.50 (2022-26), 0.39 on unseen 2015-21 | `openplan.py`, "The open" |
| Gap fill vs mirror | small edge (35% vs 33%) | gap text under "The open" |
| Level tag odds 9:30-10:00 | within ~1 pt on 2021-26 | `openplan.tag_odds` |
| Fed-day morning | ~12% quieter, both halves | `openplan.FOMC_MULT` |
| Rest-of-day size at 10:00 + tag odds by 4pm | 24% less error than ATR; odds within ~1 pt | `openplan.rest_of_day` |
| Strong first 30 min keeps going to 11:00 | 52-55% vs 50% on 6 new markets (small) | 10:00 alert, `strong_morning` |
| Stock overnight bounce (20 stocks) | SPY STRONG -> all 20 open higher more (NVDA 68% vs 57%); own selloff small edge | `stocksignals.py` |
| Open-direction model | only worked 2025-26 -> live probation, hidden until 40+ live calls beat 55% | `openmodel.py` |
| Published dip rule (RSI-2 < 5) | 69-90% wins vs 52-60%, near-miss (SPY p=0.06) -> candidate | `dipbuy.py` |
| Failed | news-day size, OPEX, Bitcoin overnight, turn-of-month, pre-holiday, VIX curve, credit, econ surprises, intraday momentum, side-first fades, double signal, laggard bounce | not used |

`signals.py` records the setup at every close and grades it at the next open (`history/forward_signals.csv`).
The site only says **"I'm confident"** after 25+ live signals beat the normal rate with p < 0.05;
if they don't, the setup is retired. Every Saturday at 10:00 ET the bot re-runs the fixed test list on fresh data.

Levels that stack within ~0.08 ATR of each other merge into one **zone**. More stacked levels means a stronger zone.

## 24/7 schedule (Eastern time)

- **Overnight, every 30 min:** futures move alerts, VIX spikes, market-moving headlines, "CPI in 30 min" warnings
- **08:00 and 09:25:** fresh game plan for every ticker
- **09:30-16:00, every 60 s:** opening-range alert, then BROKE / HOLDING / FAILED BREAKOUT / FAILED BREAKDOWN / CHOP alerts on the key zones
- **16:10:** recap that grades the morning plan, then builds the next day's plan
- **Sunday 18:30:** plan for Monday when futures reopen

Start it: `powershell -ExecutionPolicy Bypass -File run_bot.ps1` (restarts itself if it crashes).
Start it at every login: `powershell -ExecutionPolicy Bypass -File install_autostart.ps1`.
Your PC has to stay on and awake: set Sleep to Never under Settings > System > Power.

## Website (phone + desktop)

While the bot is running it serves a website:
- On this PC: http://localhost:8765
- On your phone (same Wi-Fi): http://<this PC's IP>:8765 (the bot prints the exact address when it starts)

- From anywhere, via Tailscale: http://<your-pc>.<your-tailnet>.ts.net:8765 (Tailscale has to be on, on the phone)

On iPhone, tap Share > Add to Home Screen to get it as an app icon. It refreshes every 30 seconds.
You can type any ticker into the search box to get a plan for it.
`python bot.py web` runs only the website, without the 24/7 bot.

## Phone alerts

Install the free **ntfy** app, subscribe to a topic name only you know, and put it in
`config.json` as `"ntfy_topic": "your-secret-topic"`. Or paste a Discord webhook URL into `discord_webhook`.

## About the bias score

The score (-100 to +100) is a weighted mix of trend, momentum, futures, VIX, dollar/yields/yen,
news sentiment, options positioning and gap extension. The weights are starting heuristics,
not fitted to data. **Let the bot grade itself for 30+ sessions (`python bot.py stats`) before
you trust the bias.** Then tune the weights in `build_plan()`. The levels and the
break/hold logic are the solid part. Not financial advice.

Data comes from Yahoo Finance (free and unofficial, delayed a few seconds to a minute).

| R22-25 | Morning -> rest-of-day direction (8 indices + 16 stocks) | ~52-53% everywhere: real but not usable |
| R26 | Dip-buy rule on 30 unseen tickers | **Passed**: 30/30 beat random, ~70% wins vs ~55%; now tracked on 34 tickers |
| R27 | Dip-buy improvements (8 variants) | Only deeper dips (RSI-2 < 2) improved: +0.7% vs +0.5% per trade -> STRONG tier |
| R28 | 0DTE: forecast move vs option-implied move (VIX proxy) | Sorting **passed** strongly (quiet days 97% inside implied move); strict info bar missed -> candidate, live-tracked with real SPY/QQQ 0DTE prices |
| R29 | Dip-buy with swing options (BS-priced, SPY/QQQ) | Call spreads passed (~70% wins, ~+6% of premium/trade); plain calls and weeklies lose |
| R30 | Out-of-the-money calls / ITM-on-best mix | All **lose** money (-2% to -6% a year) |
| R31 | +80/100% profit targets on dip-buy spreads | Not reachable in 3-4 days; holding up to 20 days for +100% hit ~half the time (SPY beat random; QQQ did not); pricing is an estimate |
| R32 | Real-data checks (VIX1D, CBOE PutWrite) | 0DTE quiet/loud edge **vanished** vs real 0DTE vol -> downgraded; put-selling timing: nothing |
| R33 | Dip-buy option plans with calibrated (real-chain) pricing | **None profitable** after realistic prices |
| R34 | Trump posts (2017-20, 2025) | Bigger moves in the hour after (1.3-1.6x) but not significant; direction coin flip |
| R35 | Real option prices (ThetaData) | Dip-buy swing calls/spreads +7-20%/trade (small n, promising); **SPY 0DTE iron condor at 10:00: 74% win, positive every year 2020-26 (passed)**; $300 debit spreads lose |
| R36 | Buying 0DTE calls/puts with stops and let-winners-ride | **Nothing passed**; best (range break, -30% stop) ~+4%/trade with 19% wins, no better than coin flip |
| R37 | Learn 0DTE winner traits on SPY 2020-23, sealed 2023-26 | All 11 learned rules/GBM FAILED sealed (learn +10..+44% -> sealed -17..+4%) |
| R38 | R37 lessons on unseen QQQ 0DTE; Fed 13:55 straddle | All failed (trend-aligned -6..-11%/trade; Fed straddle -6.5%) |
| R39 | Budget dip-buy calls (ask<=$4) on 30 cheaper tickers | FAILED: -22%/trade (wide bid/ask on cheap funds), random -23% |
| R40 | Learn on all years of one fund, test on the other | 2 GBM "passes" (+6..+8.5%) were same-date leakage: with new dates AND new fund they fell to -6..+4% (none sig) -> FAILED |
| R41 | 0DTE credit spread grid (SPY+QQQ real quotes) | 10am condor did NOT replicate on QQQ 2020-23; **midday condor (12:00, +/-0.5x straddle, $5 wings, hold) PASSED on SPY and QQQ 2023-26: ~67% win, +4% of risk/trade**; take-profit-50% hurts; single put/call spreads weak |
| R42 | Level breaks (PDH/PDL, 30-min range) that push +0.5 ATR before failing, 4 indices | GBM top-10% breaks pushed 61% vs 25% base on sealed 2022-26 (S&P 60%, Nasdaq 58%); missed 65% confident bar -> bot STRONG-break alert as candidate |
| R43 | Volume, VWAP, volume profile, round numbers, option open-interest walls added to the break model | Volume/VWAP matter alone but add nothing beyond momentum (sealed top-10% 59% vs 61%); OI walls between level and target: strong breaks 57% vs 60% (p 0.37) -> FAILED, bot unchanged |
| R44 | Buy-only option versions: STRONG break -> 0DTE (A), end-of-day strike magnet (C), late-day 0DTE straddles (D) | A: breaks pushed 60% but 0DTE trades -1.7%/trade (2022-23 +12%, 2024-26 -6%); C: no pinning (49% toward max-OI strike); D: -7 to -13%; B (overnight-bounce nights, next-day call ~$240): +4%/trade p 0.24, QQQ ~0, $300 account wiped out 2020-22 -> all FAILED |
| R45 | Tested timing edges with 3x ETFs instead of options; pre-Fed 0DTE call (F) | E1 overnight bounce UPRO/TQQQ +0.25%/night p 0.02; E2 dip-buy 3x +1.5%/trade 76% wins p<0.0001; E3 month-end UPRO +2.2% p 0.006 -> PASSED; $300 account 2013-26 -> $3,389 (19%/yr, worst -33%); F Fed-day call -9% FAILED |
| R46 | Evolve the 3x account (more nights, SPY core, 200-day rules) + 1999-2012 simulated crash check | V4 (SPY above 200d + 3x signals) won 2013-26 (21.5%/yr, -34%) but lost to plain E4 in 1999-2012 (3.2% vs 8.6%/yr; E4 worst -48%) -> track plain E4 (lever3x.py, $300 paper account, 15:50 heads-up) |
| R49 | STRONG level break traded with 3x ETFs (no premium) | -0.10%/trade on sealed 2022-26 (push rate is real, but misses lose more than pushes gain) -> FAILED; STRONG-break alert now says "context, not a trade" |
| R50 | 3x account + dip-buy on 30 more tickers (1x shares); $300 midday-condor account path | 30-ticker dip-buy +0.5%/trade but account -59% worst, 2020-26 negative -> FAILED. Condor with $300: one $2-wide condor risks ~40% of the account -> wiped out 2023 (SPY) and both periods (QQQ); needs ~$2,500 per condor. $2-wide tracking + size warning added to odte.py |
| R53 | Calendar timing for the 3x account: pre-holiday session, turn-of-month, FOMC-eve night | All three still positive per trade 2000-26 (p 0.035 / 0.008 / 0.008). Added to the account: pre-holiday 19.0% -> 20.5%/yr, worst -34% (KEPT, candidate; simulated 2000-02 drop deeper, -58%); turn-of-month and FOMC-eve raised returns but deepened the worst drop (-39%, -44%) -> not added |
| R54 | Intraday momentum ("noise area" breakout, Zarattini et al. 2024; last-half-hour momentum) with 3x ETFs, 2015-26 | SPX -0.01%/trade after costs (gross +0.03%), out of sample -0.07%; NDX +0.04% p 0.14; last half hour -0.10% -> FAILED |
| R55 | Midday condor re-scored for Robinhood's 3:30 pm closeout (buy back at 3:25 when within $1 of a short strike) | Live version (SPY, strikes +/-0.5x straddle, $5): +3.5%/trade held to settlement -> -1.0% with the 3:25 buy-back (near a strike 9 days in 10); only-if-crossed +0.1%; QQQ and $2 versions negative -> FAILED realism check; condor alert stopped, scorecard RETIRED |
| R56 | SVXY (short-volatility ETF, the condor's edge with no options) held while VIX < VIX3M | Passes alone ($300 -> $9,887 2011-26) but mostly from the old -1x product; current -0.5x era +9.5%/yr worst -46%; adding to the 3x system hurt (18.2%/yr, -54%) -> not used |
| R57 | FOMC-cycle even weeks (Cieslak et al. 2019) and options-expiration week | Even weeks replicate 1994-2016 (+0.12%/day edge) but reversed 2017-26 (-0.09%/day) -> FAILED; OPEX week nothing -> FAILED |
| R58 | Bitcoin "night" effect: IBIT bought at the close, sold at the open | 2024 +0.44%/night, 2025 +0.14%, 2026 -0.21%; $300 2024-26 -> $291 (worst -58%); absent in 2018-20 BTC data -> FAILED |
| R59 | Buy tomorrow-expiring ATM straddle at the open, sell at the close (Muravyev & Ni 2020 day/night option returns) | 600 random days: -4.9%/day, 28% wins, both halves negative -> FAILED |
| R60 | "Gaps fill": 3x bull fund after 1%+ gap downs / 3x bear after gap ups, open -> close, 2000-26 | Gap downs +0.14%/day p 0.32 (not significant); gap ups negative -> FAILED |
| R61 | Bond side of month-end flows: TLT/TMF over the last 3 sessions of the month | Stocks-beat-bonds months: TLT up 67%, +0.53%/window, p<0.0001. Every month-end: TLT up 63% 2002-26, 81-91% in 1988-2002 (Treasury fund data). Added TMF every month-end to the 3x account: 2013-26 20.5% -> 25.7%/yr, worst -34% -> -29%; 2002-12 simulated 12.2% -> 26.8%/yr -> KEPT (candidate). Warning: TMF windows lost 15% in 2026 after 17 up years |
| R47 | Buy the straddle 3 days before earnings, sell at the last close before the report (Gao, Xing & Zhang 2018), 40 stocks 2020-26 | -3.7%/trade at real bid/ask (n1053) -> FAILED; at mid-price fills +2.8% (the run-up is real, the spread eats it) |
| R62 | Treasury auction cycle (Lou, Yan & Zhang 2013) in TLT/TMF/TMV | Post-auction recovery gone since 2014 -> FAILED. Pre-auction dip consistent 2002-26 (-0.30% vs normal) but not confirmed on fresh 1986-2001 data (p 0.20); TMV before auctions raised returns but worst drop -51% -> not added |
| R51 | Kalshi S&P daily markets: sell overpriced longshots (buy No) | 2,230 trades 2022-26: win 94% but -1.6% per trade after fees, both halves -> FAILED |
| R52 | Kalshi vs SPY 0DTE option-implied odds (buy the cheap side when they differ by 5c+) | -13% per trade; Kalshi matches option odds within ~1-2 pts, gaps don't pay -> FAILED |
| R48 | Buy a 1-month option the day after earnings, in the reaction's direction | n522 +0.9%/trade p 0.48, median -28%; stock drift only +0.56% in 10 days -> FAILED |
| R63 | Price-action scan on SPY/QQQ/NVDA 2017-26: PDH/PDL sweep-reclaim, failed opening-range break, ORB, VWAP reclaim, trend pullback to VWAP, fair value gap, break-and-hold; 5 confluences (trend, gap, volume, time, S&P agreement); hold-to-close and stop/2R-target exits | All 7 FAILED both ways (sealed 2022-26 -0.11% to +0.03%/trade, ~0R before costs, 44-52% wins); no confluence survived correction -> intraday chart setups are coin flips here |
| R64 | Volatility-scaled sizing for the 3x account (Moreira & Muir 2017): hold less when SPY's 20-day volatility is high | 2013-26 return/drawdown worse (MAR 0.89 -> 0.81), 2002-12 sim better (0.65 -> 0.72) -> FAILED (the signals fire in volatile weeks) |
| R65 | $300 dip-buy call spreads on 34 tickers, real end-of-day quotes 2020-26; dip-buy exit vs hold toward expiry | FAILED: -48% / -61% per trade at real fills (random entries -42%); SPY ~0%, QQQ -1%; other tickers -49% (spread costs on thin options) |
