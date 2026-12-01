# One-Good-Ride cbBTC Momentum Bot

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/c/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/DLiiMaGaming/btc-race-24h-20261201/rank.svg)](https://make.fun/c/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/DLiiMaGaming/btc-race-24h-20261201/reward.svg)](https://make.fun/c/btc-race-24h-20261201-1800)

Entry for [Race a BTC trading bot live for 24 hours](https://make.fun/c/btc-race-24h-20261201-1800) on make.fun: a bot that trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, on 1-minute on-chain bars, starting with $1,000 of paper money. Nothing is traded for real.

## Strategy

The dev window is a slow grind up with shallow pullbacks and ~7 bps of 1-minute noise against a ~26 bps full round-trip cost, so frequent trading loses to fees (the EMA-cross house bot scores −$107 on dev; dip scalpers −$16 to −$27). This bot therefore takes at most two rides per window:

- **Enter:** the whole cash on the first real 30-minute momentum — +30 bps over 30 bars while the price holds above its 60-bar EMA. After bar 960 the bar drops to +15 bps so a quiet window still produces the one trade the guardrail asks for.
- **Exit:** the whole position when the close falls 90 bps under the peak close since entry, or 150 bps under the volume-weighted fill price.
- **Cooling-off:** 300 bars after an exit before a second ride may start, so a choppy stretch cannot whipsaw it back in.

## Local grade (published dev window)

`node cli/makefun.mjs grade-local --kit <kit> --bot . --driver process`:

| | Net PnL | Trades | Max DD |
|---|---:|---:|---:|
| Full dev window | +$41.37 | 2 | 1.12% |
| First half (standalone) | +$34.16 | 1 | — |
| Second half (standalone) | +$2.49 | 1 | — |

House baselines on the same window: buy-and-hold +$25.26, momentum +$29.67, ema-cross −$107.37.

## Run

`main.py` (Python 3.13, standard library only) speaks `agent-fun/bars-replay/v1`; `vendor/makefun_bars.py` is the kit's SDK shim, copied byte for byte. Deterministic: every decision is a pure function of the bars sent — no clock, no network, no environment, no randomness.

## License

MIT — see [LICENSE](LICENSE).
