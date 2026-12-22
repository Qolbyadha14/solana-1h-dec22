# Strategy notes

Template: `solana-bars-1h`, `bars-forward-72h`, net PnL. Capital
10,000 USDC paper, seven symbols (FARTCOIN, JITOSOL, POPCAT, RAY, SOL,
WETH, WIF), one-bar latency, 25% max weight per name, 10 bps fee +
5 bps slippage, no shorts/leverage. Guardrails: at least 8 trades,
max drawdown at most 25%. A prize also requires beating the house
buy-and-hold baseline on the sealed final window (25-28 Dec UTC).

Field pattern at build time (titles/scores only): most scored entries
were negative and the positive tail was washout/dip-buying, not
momentum rotation. Local parameter sweeps on the frozen 136-bar dev
window (rolling 72h slices + price-inverted slices) found that a core
position and an averaging-down ladder both diluted the washout entries,
while full-size (24%/name, 95% sleeve) cash-by-default dip entries
improved dev, rolling mean/median, and inverted mean together.

Local protocol-level replay (next-open fills, 15 bps/side), run twice
with identical replies: dev 136h PnL +$957.16, 26 trades, max
drawdown 3.69% (buy-and-hold -$863.22); rolling 72h x65 mean +$147.72,
median +$97.72, min -$139.19, beat buy-and-hold 54/65, min trades 9,
worst drawdown 3.81%; inverted 72h x65 mean +$80.43. Synthetic 72h:
flat -$1.20/8 trades, melt-up +$26.80, steady crash -$2,065.04 with
20.54% drawdown (inside the 25% guardrail), -30% spike -$29.66.
These are local simulations, not the sealed final result.
