# Round 3 results (test from 2013-10-03)

## R3-A combined model, confident on ~40% of days

| target | split | days/wk | right % | best naive % | p | avg bp/day | after cost | always-long same days | pass |
|---|---|---|---|---|---|---|---|---|---|
| overnight 4:00->9:30 | train | 2.0 | 60.5 (up calls 66.0%, down 54.9%, 50.4% up) | 54.6 | 0.0 | 8.59 | 7.59 | 4.92 |  |
| overnight 4:00->9:30 | test | 1.92 | 54.7 (up calls 61.3%, down 48.4%, 49.0% up) | 55.5 | 0.7012 | 5.8 | 4.8 | 4.42 |  |
| 9:30->4:00 | train | 2.0 | 52.5 (up calls 55.1%, down 50.0%, 49.2% up) | 51.7 | 0.2311 | 8.05 | 7.05 | 2.64 |  |
| 9:30->4:00 | test | 2.01 | 49.4 (up calls 51.7%, down 46.5%, 54.5% up) | 53.8 | 0.9995 | 4.21 | 3.21 | -0.38 |  |
| close->close | train | 2.0 | 54.6 (up calls 60.0%, down 49.7%, 47.5% up) | 53.2 | 0.1027 | 10.46 | 9.46 | 10.41 |  |
| close->close | test | 1.89 | 51.0 (up calls 57.0%, down 44.9%, 50.4% up) | 54.6 | 0.9944 | 8.05 | 7.05 | 8.4 |  |

## R3-B selloff bounce, overnight, other markets

| market | train up% (normal) | test up% (normal) | test p | test avg bp (normal) | pass |
|---|---|---|---|---|---|
| SPY | 62.9 (54.6) n=766 | 63.3 (55.5) n=455 | 0.0004 | 15.4 (3.1) | YES |
| QQQ | 58.4 (54.3) n=807 | 58.4 (56.2) n=437 | 0.1853 | 15.5 (4.7) | no |
| IWM | 61.3 (53.8) n=697 | 55.9 (55.9) n=433 | 0.5048 | 5.8 (6.1) | no |
| DIA | 62.4 (53.5) n=704 | 59.4 (54.4) n=434 | 0.0174 | 6.5 (2.7) | YES |