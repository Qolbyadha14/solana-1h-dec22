# Solana 1H Washout Bot (Dec 22)

[![make.fun bounty](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f/Qolbyadha14/solana-1h-dec22/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-8d67937f/Qolbyadha14/solana-1h-dec22/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-8d67937f)

Deterministic paper-trading bot for make.fun's `solana-bars-1h`
template (`bars-replay/v1`, ranked by net PnL on a sealed 72-hour
forward window). Paper money only; no real funds traded.

Cash by default. The bot only spends on a washout: a symbol down at
least 3% over its last eight hourly closes, deepest first, sized at
24% of equity per name with a 95% total sleeve and at most six names.
Exits bank +3.5%, cut -6%, trail 1.2% once +1.5% is seen, and recycle
capital after 24 bars, with a three-bar re-entry cooldown. A small
guardrail pulse guarantees the eight-trade minimum on a flat tape.

`main.py` is the entrypoint (Python 3.13, standard library only, no
network/clock/randomness); `vendor/makefun_bars.py` is the kit SDK
shim, byte-for-byte. See `STRATEGY.md` for the research notes and
local replay results. MIT licensed.
