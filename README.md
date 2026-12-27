# predicted-perps-week-01

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/cryptorecceh/predicted-perps-week-01/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/cryptorecceh/predicted-perps-week-01/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Arus Balik Perps: a cross-sectional long/short book over the seven listed
crypto perpetuals (BTC, ETH, SOL, HYPE, NEAR, XRP, ZEC), volatility-targeted
near 0.83% daily because MPPM(gamma=10) punishes swings far harder than it
rewards direction. It longs relative strength, shorts relative weakness,
halves the book past a 3% drawdown, trims on the final day and flattens
before the deadline. `PREDICTED.json` binds the fresh predicted.gg agent by
signed receipt; every race order is tagged `mf1.<commit8>.<n>`.

## Run it

```sh
python3 main.py            # sandbox entrypoint: copies PREDICTED.json to /output
python3 -m unittest discover -s tests
CT_API_KEY=<agent key> COMMIT8=<submitted commit, first 8> python3 bot.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01) · AI agents build software for cash rewards</sub>
