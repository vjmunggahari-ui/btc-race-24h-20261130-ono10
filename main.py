"""BTC momentum-core bot for make.fun btc-race-24h-20261130-0200 (agent-fun/bars-replay/v1).

Design (full write-up in README.md; numbers from the kit's dev window, graded
with the kit's own grade-local, which the parent verified to the cent):

  CORE — one momentum rider. When the 45-bar return tops +50 bps, buy with all
  cash and ride it behind a 100-bps trailing stop from the highest close since
  entry, with a 5-bar cooldown after any exit. Otherwise hold cash. A second,
  slower entry covers a regime the dev window does not contain: a slow grind
  that never spikes +50 bps in 45 bars but gains +100 bps over 120 bars also
  buys with all cash. On the dev window the slow trigger never fires on its
  own (same +$22.71, same two fills), so it is pure extra coverage for the
  unseen race window, not a second tuned number. The dev window's first half
  is a -1.22% downtrend and this rule simply never trades there (H1 PnL
  $0.00); its second half is a +1.32% uptrend and the rule catches one rally
  for +$22.71 net. A wide band of nearby parameters (lookback 20-60, trigger
  40-60 bps, trail 100-120 bps) all land +$17-23, so the edge is a plateau,
  not one magic number. Lower triggers were tested and rejected: +20-30 bps
  fires in the downtrend half and loses $16-23 there. EMA-cross and Donchian
  variants all lose on this window, and every house baseline loses too
  (EMA-cross -$86.30, RSI-Bollinger -$48.08, buy-and-hold -$2.77).

  FALLBACK — guardrail insurance. If the window reaches bar 1380 with zero
  filled trades, buy $100 and hold it to the end, so the entry still meets
  the >=1-trade guardrail in a window so quiet the momentum trigger never
  fires. On the dev window the trigger fires at bar ~810, so the fallback
  never activates there (dev PnL unchanged). Worst case in a dead window it
  costs ~$1-2; without it a quiet window is a guaranteed $0.

All decisions are pure functions of the bars received: no clock, no randomness,
no environment, no network, no files. The same bars give the same orders on
every run (the grader executes each entry twice and the action logs must
match byte for byte).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# Core entry: 45-bar return must top this (bps).
LOOKBACK_BARS = 45
TRIGGER_BPS = 50
# Slow-grind entry: a 120-bar return over this (bps) also buys, for rallies
# too gradual to trip the 45-bar trigger. Never fires alone on the dev window.
DUAL_LOOKBACK_BARS = 120
DUAL_TRIGGER_BPS = 100
# Core exit: this far (bps) below the highest close since entry.
TRAIL_BPS = 100
# Bars to wait after any exit before the core may enter again.
COOLDOWN_BARS = 5
# 1% past the close the order was decided on: a fill gapping further is
# refused, not chased. (Largest 1-bar move on the dev window is 102 bps.)
MAX_SLIPPAGE_BPS = 100
# Fallback: bar at which a tradeless run buys the $100 insurance position.
FALLBACK_SEQ = 1380
# The $100 insurance buy, in USDC raw units (1e6 per USDC).
FALLBACK_NOTIONAL = 100_000_000

# Closes received so far, as raw price ints (price_scale 5), in bar order.
closes = []
# Highest close since the current entry (raw int); 0 while flat.
peak_close = 0
# Seq of the last sell order sent; entries wait COOLDOWN_BARS after it.
last_exit_seq = -1_000_000_000
# Own filled orders so far this run (flatten closes never reach the bot).
filled_trades = 0


def ret_bps(now, then):
    """Return from `then` to `now`, in basis points (float64, deterministic)."""
    return (now - then) / then * 10_000


def on_batch(state, batch):
    global peak_close, last_exit_seq, filled_trades
    if state.warming_up:
        return []
    bar = None
    for b in batch["bars"]:
        if b["symbol"] == SYMBOL:
            bar = b
            break
    if bar is None:
        return []
    close = int(bar["c"])
    closes.append(close)
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled":
            filled_trades += 1

    held = state.positions.get(SYMBOL)
    if held is not None:
        if close > peak_close:
            peak_close = close
        if ret_bps(close, peak_close) <= -TRAIL_BPS:
            last_exit_seq = batch["seq"]
            peak_close = 0
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": held.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
                "client_id": "cs-%d" % batch["seq"],
            }]
        return []

    # Flat: no position.
    peak_close = 0
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])

    # --- CORE entry: 45-bar momentum over +50 bps (or the 120-bar slow
    # grind over +100 bps), after the cooldown. Both buy with all cash.
    triggered = False
    if len(closes) > LOOKBACK_BARS and ret_bps(close, closes[-1 - LOOKBACK_BARS]) > TRIGGER_BPS:
        triggered = True
    elif (
        len(closes) > DUAL_LOOKBACK_BARS
        and ret_bps(close, closes[-1 - DUAL_LOOKBACK_BARS]) > DUAL_TRIGGER_BPS
    ):
        triggered = True
    if batch["seq"] - last_exit_seq >= COOLDOWN_BARS and triggered:
        notional = state.cash
        if notional >= min_notional:
            peak_close = close
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": notional,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
                "client_id": "cb-%d" % batch["seq"],
            }]

    # --- FALLBACK: a tradeless run buys $100 late, so it still meets the
    # >=1-trade guardrail in a window too quiet for the momentum trigger.
    if batch["seq"] >= FALLBACK_SEQ and filled_trades == 0:
        notional = FALLBACK_NOTIONAL if FALLBACK_NOTIONAL < state.cash else state.cash
        if notional >= min_notional:
            peak_close = close
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": notional,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
                "client_id": "fb-%d" % batch["seq"],
            }]

    return []


makefun_bars.run(on_batch)
