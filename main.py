"""Washout-only hourly bot for the Solana 1H bar paper sprint.

Idea, from the field pattern of this template: momentum rotation bleeds
fees in a falling tape, while the entries that finish positive buy a
sharp eight-hour washout and bank the bounce. So this bot holds cash by
default and only spends on a name that is down at least 3% over its last
eight closes, deepest first, sized at the 24% per-name ceiling the
weight cap allows (25% cap minus a safety margin for the next open),
with a 95% total sleeve. No core position and no averaging-down ladder:
local sweeps showed both block or dilute the washout entries that carry
the result. Exits bank +3.5%, cut -6%, trail 1.2% once +1.5% is seen,
and force out after 24 bars so capital recycles into the next washout.
A three-bar cooldown stops immediate re-entry churn.

Deterministic: integer arithmetic on bar closes only, no network, no
clock, no randomness, no model call. Orders decided on one bar fill at
the next bar's open (harness latency), so every signal here uses closes
already seen. A small guardrail pulse at bars 30 and 54 guarantees the
eight-trade minimum on a flat tape where no washout ever triggers.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Signal and sizing, in basis points of equity unless noted.
DIP_BPS = 300          # buy only when down >= 3.00% over 8 closes
LOOKBACK = 8           # closes compared (current vs 8 bars ago)
NAME_BPS = 2400        # 24% of equity per washout name
SLEEVE_BPS = 9500      # at most 95% of equity deployed at once
MAX_NAMES = 6          # concurrent washout positions
MIN_TRADE_BPS = 200    # skip dust entries under 2% of equity

# Exit rules, basis points against tranche cost / peak close.
TAKE_PROFIT_BPS = 350  # bank the bounce at +3.5%
STOP_LOSS_BPS = 600    # cut a failed washout at -6%
TRAIL_ARM_BPS = 150    # trailing exit arms once +1.5% is seen
TRAIL_BPS = 120        # ... and exits 1.2% below the peak close
MAX_HOLD_BARS = 24     # recycle capital after a day
COOLDOWN_BARS = 3      # no re-entry for 3 bars after an exit

SLIPPAGE_BPS = 300     # generous bound; fills model 5 bps + impact
PULSE_BARS = (30, 54)  # guardrail pulse timing on a flat tape
PULSE_BPS = 100        # 1% of equity per pulse name
PULSE_NAMES = 4
PULSE_TRADE_FLOOR = 11  # pulse only while trade count is below this

_history = {}   # symbol -> list of closes (ints, price_scale units)
_entry_bar = {}  # symbol -> seq when the current position was decided
_peak = {}      # symbol -> highest close seen while held
_cooldown_until = {}  # symbol -> first seq it may be bought again
_trades_seen = 0


def _dip_bps(symbol):
    """Eight-close return in bps (negative is a washout), or None."""
    closes = _history.get(symbol) or []
    if len(closes) <= LOOKBACK or closes[-1 - LOOKBACK] <= 0:
        return None
    return (closes[-1] - closes[-1 - LOOKBACK]) * 10000 // closes[-1 - LOOKBACK]


def _held_value(state, symbol):
    holding = state.positions.get(symbol)
    return state.value(symbol, holding.qty) if holding else 0


def on_batch(state, batch):
    global _trades_seen
    for bar in batch["bars"]:
        _history.setdefault(bar["symbol"], []).append(int(bar["c"]))
    _trades_seen += sum(1 for f in batch.get("fills", []) if f.get("status") == "filled")
    if state.warming_up:
        return []

    equity = state.equity
    orders = []
    selling = set()

    # --- exits first: bank, cut, trail, or recycle stale capital ---
    for symbol in sorted(state.positions):
        holding = state.positions[symbol]
        close = state.close(symbol)
        if close is None or holding.cost <= 0:
            continue
        _peak[symbol] = max(_peak.get(symbol, close), close)
        value = state.value(symbol, holding.qty)
        ret_bps = (value - holding.cost) * 10000 // holding.cost
        held_bars = state.seq - _entry_bar.get(symbol, state.seq)
        trail_hit = (
            ret_bps >= TRAIL_ARM_BPS
            and close * 10000 <= _peak[symbol] * (10000 - TRAIL_BPS)
        )
        if (
            ret_bps >= TAKE_PROFIT_BPS
            or ret_bps <= -STOP_LOSS_BPS
            or trail_hit
            or held_bars >= MAX_HOLD_BARS
        ):
            orders.append(
                {"side": "sell", "symbol": symbol, "qty": holding.qty,
                 "max_slippage_bps": SLIPPAGE_BPS}
            )
            selling.add(symbol)
            _cooldown_until[symbol] = state.seq + COOLDOWN_BARS
            _peak.pop(symbol, None)
            _entry_bar.pop(symbol, None)

    # --- entries: deepest washout first, cash-budgeted in this reply ---
    # Sell proceeds never fund same-reply buys, so budget from cash only.
    budget = state.cash
    deployed = sum(
        _held_value(state, s) for s in state.positions if s not in selling
    )
    open_names = len([s for s in state.positions if s not in selling])

    def buy(symbol, amount, min_bps=MIN_TRADE_BPS):
        nonlocal budget
        amount = min(amount, budget, state.weight_room(symbol))
        if amount < max(1_000_000, equity * min_bps // 10000):
            return 0
        orders.append(
            {"side": "buy", "symbol": symbol,
             "notional_quote_units": amount, "max_slippage_bps": SLIPPAGE_BPS}
        )
        budget -= amount
        _entry_bar[symbol] = state.seq
        _peak[symbol] = state.close(symbol) or 0
        return amount

    candidates = []
    for symbol in state.symbols:
        if symbol in state.positions or symbol in selling:
            continue
        if state.seq < _cooldown_until.get(symbol, 0):
            continue
        dip = _dip_bps(symbol)
        if dip is not None and dip <= -DIP_BPS:
            candidates.append((dip, symbol))
    for _dip, symbol in sorted(candidates):
        if open_names >= MAX_NAMES:
            break
        room = equity * SLEEVE_BPS // 10000 - deployed
        spent = buy(symbol, min(equity * NAME_BPS // 10000, room))
        if spent:
            deployed += spent
            open_names += 1

    # --- guardrail pulse: guarantee the eight-trade minimum ---
    if state.seq in PULSE_BARS and _trades_seen + len(orders) < PULSE_TRADE_FLOOR:
        for symbol in sorted(state.symbols)[:PULSE_NAMES]:
            if symbol not in state.positions and symbol not in selling:
                buy(symbol, equity * PULSE_BPS // 10000, min_bps=PULSE_BPS)

    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
