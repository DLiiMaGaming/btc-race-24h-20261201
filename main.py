# SPDX-License-Identifier: MIT
"""One-good-ride momentum bot for make.fun btc-race-24h-20261201-1800.

Trades cbBTC/USDC on 1-minute bars, long only, $1,000 paper money.

Idea (measured on the published dev window, not fitted to a leaderboard):
the dev window is a slow grind up with shallow pullbacks and 1-minute noise
of ~7 bps against a ~26 bps full round-trip cost, so frequent trading loses
to fees on every variant tried (EMA-cross house bot: -$107 on dev; dip
scalpers: -$16..-$27). The bot therefore takes at most two rides per
window: it buys the whole cash on the first real 30-minute momentum
(+30 bps over 30 bars, while the price holds above its 60-bar EMA), then
rides the drift with a 90 bps trailing stop under the peak close and a
-150 bps stop against its volume-weighted fill price. A second ride needs
300 bars of cooling-off after the first exit, so a choppy stretch cannot
whipsaw it back in. After bar 960 the momentum bar drops to +15 bps so a
quiet window still produces the one trade the guardrail asks for.

Local grade on the published dev window (kit grade-local, process driver):
net PnL +$41.37, both chronological halves positive in standalone runs
(first half +$34.16, second half +$2.49), 2 trades, max drawdown 1.12%.

Deterministic: every decision is a pure function of the bars the harness
has sent (closes, the 60-bar EMA, the 30-bar return, fills). No clock, no
network, no environment, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Entry: 30-bar return in bps that counts as real momentum.
MOM_BPS = 30
# Late in the window a quieter bar counts, so the bot still takes its ride.
LATE_BAR = 960
LATE_MOM_BPS = 15
# Trend filter: the slow EMA span, seeded as the mean of its first span.
EMA_SPAN = 60
# Exit: trailing stop, bps under the peak close since entry.
TRAIL_BPS = 90
# Exit: hard stop, bps under the volume-weighted fill price.
STOP_BPS = -150
# At most two rides per window; a ride may only start this many bars after
# the previous exit was decided.
MAX_RIDES = 2
COOLDOWN_BARS = 300
# Slippage cap on every order, bps past the close it was decided on.
MAX_SLIPPAGE_BPS = 100

closes = []
ema60 = None
ema_warm = []
peak_close = 0.0
fill_price = 0.0  # volume-weighted fill price of the open position (raw units)
fill_qty = 0
rides = 0
last_exit_seq = None
held = False


def on_batch(state, batch):
    global ema60, peak_close, fill_price, fill_qty, rides, last_exit_seq, held

    bar = None
    for b in batch["bars"]:
        if b["symbol"] == SYMBOL:
            bar = b
            break
    if bar is None:
        return []

    close = float(int(bar["c"]))
    closes.append(close)

    # Fold this batch's fills into the position's volume-weighted fill price.
    for f in batch.get("fills", []):
        if f.get("symbol") != SYMBOL or f.get("status") != "filled":
            continue
        price = float(int(f["price"]))
        qty = float(int(f["qty"]))
        if f["side"] == "buy":
            if fill_qty + qty > 0:
                fill_price = (fill_price * fill_qty + price * qty) / (fill_qty + qty)
            fill_qty += qty
        elif f["side"] == "sell":
            fill_qty -= qty
            if fill_qty <= 0:
                fill_qty = 0
                fill_price = 0.0

    # The 60-bar EMA: mean of its first span, then 2 / (span + 1) per close.
    if ema60 is None:
        ema_warm.append(close)
        if len(ema_warm) == EMA_SPAN:
            ema60 = sum(ema_warm) / EMA_SPAN
    else:
        ema60 += (2.0 / (EMA_SPAN + 1)) * (close - ema60)

    holding = state.positions.get(SYMBOL)
    if holding is None and held:
        # The position just emptied: one ride is over.
        rides += 1
        held = False
        peak_close = 0.0
    if holding is not None:
        held = True

    if state.warming_up:
        return []

    if holding is not None:
        if close > peak_close:
            peak_close = close
        gain_bps = (close - fill_price) / fill_price * 10000.0 if fill_price > 0 else 0.0
        trail_bps = (peak_close - close) / peak_close * 10000.0 if peak_close > 0 else 0.0
        if trail_bps >= TRAIL_BPS or gain_bps <= STOP_BPS:
            last_exit_seq = state.seq
            return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []

    # Flat: look for the next ride.
    if rides >= MAX_RIDES:
        return []
    if last_exit_seq is not None and state.seq - last_exit_seq < COOLDOWN_BARS:
        return []
    if len(closes) <= 30:
        return []
    ret30_bps = (close / closes[-31] - 1.0) * 10000.0
    mom_need = LATE_MOM_BPS if state.seq >= LATE_BAR else MOM_BPS
    if ret30_bps < mom_need:
        return []
    if ema60 is not None and close <= ema60:
        return []
    if state.cash < 1000000:
        return []
    return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": state.cash,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


makefun_bars.run(on_batch)
