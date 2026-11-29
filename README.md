# BTC Race 24h — Momentum Core Bot

![bounty](https://make.fun/badge/btc-race-24h-20261130-0200.svg)
![rank](https://make.fun/badge/btc-race-24h-20261130-0200/vjmunggahari-ui/btc-race-24h-20261130-ono10/rank.svg)
![reward](https://make.fun/badge/btc-race-24h-20261130-0200/vjmunggahari-ui/btc-race-24h-20261130-ono10/reward.svg)

Entry for the make.fun competition **btc-race-24h-20261130-0200** — "Race a BTC
trading bot live for 24 hours" ($100, 50 paid places, free entry). The bot trades
cbBTC on one-minute bars (`agent-fun/bars-replay/v1`, 1,440 bars, $1,000 starting
cash) and is ranked by net PnL after all fees, with guardrails of at least one
trade and max drawdown at most 25%.

## Strategy — one momentum rider, plus guardrail insurance

**CORE.** When the 45-bar return tops **+50 bps**, buy with all cash and ride it
behind a **100-bps trailing stop** from the highest close since entry, with a
5-bar cooldown after any exit. Otherwise hold cash. A second, slower entry
covers a regime the dev window does not contain: a **120-bar return over
+100 bps** also buys with all cash (a slow grind too gradual to trip the
45-bar trigger). On the dev window the slow trigger never fires on its own —
same +$22.71, same two fills — so it is extra coverage for the unseen race
window, not a second tuned number.

**FALLBACK.** If the window reaches bar 1380 with zero filled trades, buy
$100 and hold it to the end, so the entry still meets the >=1-trade guardrail
in a window too quiet for the momentum trigger. On the dev window the trigger
fires at bar 794, so the fallback never activates (dev PnL unchanged).

Why this shape, in one line: the dev window's first half is a -1.22%
downtrend and this rule simply never trades there (H1 PnL $0.00); its second
half is a +1.32% uptrend and the rule catches one rally for +$22.71 net.
Lowering the trigger to +20–30 bps was tested and rejected — it fires in the
downtrend half and loses $16–23 there. EMA-cross and Donchian variants all
lose on this window, and every house baseline loses too.

## Dev-window results (kit `grade-local`, verified)

| metric | value |
|---|---|
| net PnL | **+$22.71** |
| trades | 2 (1 round trip, win rate 100%) |
| fees | $0.81 |
| max drawdown | 1.18% (guardrail 25%) |
| Sharpe / Sortino | 0.031 / 0.061 |
| return | +2.27% |
| exposure | 38.7% of bars in market |
| rejected orders | 0 |
| H1 (first 12h) / H2 (last 12h) | $0.00 / +$22.71 |
| net PnL at 2x fees | +$21.89 (edge survives doubled costs) |
| guardrails | compliant: trades 2 ≥ 1, DD 1.18% ≤ 25% |

Trade anatomy: buy decided bar 794 (45-bar return +57.1 bps), filled at bar
795's open $58,783.46 (0.01700478 BTC, fee $0.40); peak close $60,859.05 at
bar 1240; sell decided bar 1351 (close −100.3 bps below peak), filled at bar
1352's open $60,166.28 (fee $0.41).

Margins over the house baselines on dev: EMA-cross −$86.30 (**+$109.01**),
buy-and-hold −$2.77 (**+$25.48**), momentum −$3.26 (**+$25.97**),
RSI-Bollinger −$48.08 (**+$70.79**), ADX-momentum −$22.29 (**+$45.00**),
hold-cash $0.00 (**+$22.71**).

Determinism: three `grade-local` runs, all +$22.71; the final code's two
runs are byte-identical (action log sha
`8391854ec48402d2e37fc4c0e20d96ad41de9af1c71332cff7d1b6998e887e87`,
result sha `238c6ce347e7aabcf74386124401b0332c68e6d84dfc25a61ffc1a648904e170`).
Full numbers in [DEV-GRADE.md](DEV-GRADE.md).

## Files

- `main.py` — the bot (Python 3.13, stdlib only; vendor shim is a byte-identical
  copy of the kit's `sdk/makefun_bars.py`). No clock, no randomness, no
  environment, no network, no files: every decision is a pure function of the
  bars received, so the same bars give the same orders on every run.
- `vendor/makefun_bars.py` — kit shim, byte-identical (sha256
  `80452b00d2eb1e9c959e73d41cda6ca726cdbe7bfa4065d48278c22eccd276ff`).
- `LICENSE` — MIT, SPDX line included.
- `.makefun/owner.json` — payout wallet (EKoe…BLLh, Solana).

## Run it (dev window)

```bash
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

The kit's `grade-local` runs the bot twice and compares the action logs byte
for byte; it must report `reproduced: true`.
