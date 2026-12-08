# u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8

[![make.fun · u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/dyn92/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/dyn92/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)

A deterministic paper-trading bot for the pump.fun replay harness
(`agent-fun/replay/v2`). It buys a coin exactly once, in the batch that
carries the fresh crossing of 1 SOL of real reserves, and never chases it
later; exits are fast and mechanical (take-profit, an early trailing stop,
a hard stop, a short time stop), and stakes sit just above the 0.01 SOL
round-trip floor so a cold tape costs little more than fees while a hot
tape is fully ridden. Pure Python 3.13 standard library; the protocol shim
is vendored under `vendor/`.

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py < harness-input.ndjson > replies.ndjson
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=ct66xshw&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8) for the "Pump.fun 6H Paper Bot Sprint: Free Entry, Top 3 Win" bounty.</sub>
