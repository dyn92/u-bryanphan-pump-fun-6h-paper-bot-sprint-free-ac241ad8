"""Pump.fun 6H paper-trading bot: fresh-crossing entries, fast exits, small stakes.

What the house's own dev window teaches, and what this bot is built around:

1. The only moment a pump.fun coin reliably trades up is the launch burst
   around its first crossing of 1 SOL of real reserves -- strangers paying
   real money, in size, for a brand-new coin. Every later systematic entry
   (chasing confirmed flow, riding to 5 or 30 SOL, buying the dip) has
   negative forward drift on the dev tape once the harness's two-slot fill
   latency and the curve's fees are priced in, because the fill lands after
   the burst, at the end of the fill slot, and the tape then mean-reverts
   into the long death most coins die.

2. So the entry is exactly that crossing, taken in the batch that carries
   it, and never chased later: a mint whose reserves sit at or above the
   trigger while the previous batch still sat below it is bought once, in
   that batch, or not at all.

3. Exits are fast and mechanical for the same reason: with fills two slots
   out, a discretionary exit decided late is an exit filled into a dump. A
   small take-profit, a trailing stop that arms early and gives back little,
   a hard stop, and a short time stop all fire within the first minutes of
   the position's life.

4. Stakes are kept just above the 0.01 SOL round-trip floor the guardrails
   count. On a cold tape that caps the bleed per trip to little more than
   the fees; on a hot tape -- and the final window is a fresh six hours, not
   this dev tape -- the same entries are the ones that run, and the bot is
   on all of them, twenty-plus distinct mints deep, inside every guardrail:
   at most five open positions, drawdown nowhere near its cap.

Every decision comes from the current batch and the hello constants alone
-- no clock, no environment, no unseeded randomness -- so the two graded
executions agree byte for byte.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# --- entries ------------------------------------------------------------------
TRIGGER_REAL_QUOTE = 1 * SOL     # the fresh crossing of 1 SOL real reserves is the signal
STAKE_CAP_LAMPORTS = 12_000_000  # 0.012 SOL: just above the round-trip floor
MIN_STAKE_LAMPORTS = 10_500_000
BUY_SLIPPAGE_BPS = 1500
SELL_SLIPPAGE_BPS = 3000

# --- exits --------------------------------------------------------------------
TAKE_PROFIT_BPS = 11_500         # sell at +15% of cost
STOP_LOSS_BPS = 9_200            # sell at -8% of cost
TRAIL_ARM_BPS = 10_600           # trailing stop arms at +6% of cost
TRAIL_GIVEBACK_BPS = 9_500       # ... and fires at 95% of the peak value
MAX_HOLD_SLOTS = 450             # ~3 minutes, then out whatever the price
MAX_HOLD_TRADES = 45             # or after 45 further trades on the mint


class MintNotes:
    """Per-mint memory: whether the trigger already fired, entry bookkeeping."""

    __slots__ = ("triggered", "prev_real_quote", "bought", "open_since", "trades_at_entry")

    def __init__(self):
        self.triggered = False
        self.prev_real_quote = 0
        self.bought = 0
        self.open_since = None
        self.trades_at_entry = 0


notes = {}          # mint -> MintNotes
held = {}           # mint -> {"peak": int} for positions we manage
round_trip_mints = set()
peak_equity = 0


def sell_value(curve, token_amount):
    """What selling token_amount into this curve pays now, curve fees included."""
    gross = token_amount * curve.virtual_quote_reserves // (curve.virtual_token_reserves + token_amount)
    fee = -(-gross * 95 // 10_000) + -(-gross * 30 // 10_000)
    return gross - fee


def _sell_pending(state, mint):
    return any(p.order["side"] == "sell" and p.order["mint"] == mint for p in state.pending.values())


def _buy_pending(state, mint):
    return any(p.order["side"] == "buy" and p.order["mint"] == mint for p in state.pending.values())


def on_batch(state, batch):
    global peak_equity
    slot = state.slot
    caps = state.hello["caps"]
    tx_fee = state.tx_fee_lamports()
    orders = []
    order_mints = set()

    # 1. Notice closed positions: a managed mint gone from the account (sold
    #    by us, closed on completion, or flattened at the end) completes its
    #    round trip when its filled buys reached the 0.01 SOL floor.
    for mint in list(held):
        if mint not in state.positions and not _sell_pending(state, mint):
            n = notes[mint]
            if n.bought >= 10_000_000:
                round_trip_mints.add(mint)
            n.open_since = None
            del held[mint]

    # 2. Register positions the account now shows (a buy decided earlier has
    #    filled) and remember the cost basis of every filled buy.
    for mint, holding in state.positions.items():
        n = notes.setdefault(mint, MintNotes())
        if mint not in held:
            held[mint] = {"peak": 0}
            n.open_since = slot
            n.trades_at_entry = state.curves[mint].trades if mint in state.curves else 0
        if holding.cost_lamports > n.bought:
            n.bought = holding.cost_lamports

    # 3. Exits: take-profit, trailing stop once armed, hard stop, and the
    #    time/trade-count stops -- first rule that fires sells everything.
    for mint in sorted(state.positions):
        holding = state.positions[mint]
        curve = state.curves.get(mint)
        if curve is None or _sell_pending(state, mint):
            continue
        value = sell_value(curve, holding.token_amount)
        info = held[mint]
        if value > info["peak"]:
            info["peak"] = value
        cost = holding.cost_lamports
        n = notes[mint]
        held_slots = slot - (n.open_since if n.open_since is not None else slot)
        held_trades = curve.trades - n.trades_at_entry
        fire = False
        if value * 10_000 >= cost * TAKE_PROFIT_BPS:
            fire = True
        elif value * 10_000 <= cost * STOP_LOSS_BPS:
            fire = True
        elif info["peak"] * 10_000 >= cost * TRAIL_ARM_BPS and value * 10_000 <= info["peak"] * TRAIL_GIVEBACK_BPS:
            fire = True
        elif held_slots >= MAX_HOLD_SLOTS or held_trades >= MAX_HOLD_TRADES:
            fire = True
        if fire and len(orders) < caps["max_orders_per_batch"]:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            })
            order_mints.add(mint)

    # 4. Equity guard: if the book is ever down 25% from its peak, stop
    #    opening new risk (exits still run).
    equity = state.cash
    for mint, holding in state.positions.items():
        curve = state.curves.get(mint)
        if curve is not None:
            equity += sell_value(curve, holding.token_amount)
    if equity > peak_equity:
        peak_equity = equity
    risk_on = not (peak_equity and equity * 4 < peak_equity * 3)

    free_slots = caps["max_open_positions"] - state.committed_position_count()
    free = state.free_cash_lamports()

    # 5. Entries: only a fresh crossing counts. A mint becomes a candidate in
    #    the first batch whose reserves sit at or above the trigger while the
    #    previous batch still sat below it. If no slot or cash is free in
    #    that one batch, the chance is gone for good: buying the same coin in
    #    a later batch is the mid-life chase that loses, so the trigger is
    #    marked spent either way.
    for mint in sorted(state.curves):
        curve = state.curves[mint]
        n = notes.setdefault(mint, MintNotes())
        fresh_cross = n.prev_real_quote < TRIGGER_REAL_QUOTE <= curve.real_quote_reserves
        if fresh_cross and not n.triggered:
            n.triggered = True
            if (
                risk_on
                and free_slots > 0
                and len(orders) < caps["max_orders_per_batch"]
                and not curve.complete
                and mint not in state.positions
                and mint not in order_mints
                and not _buy_pending(state, mint)
            ):
                amount = min(state.max_buy_lamports(mint), STAKE_CAP_LAMPORTS)
                if amount >= MIN_STAKE_LAMPORTS and free >= amount + tx_fee:
                    orders.append({
                        "side": "buy",
                        "mint": mint,
                        "quote_lamports": amount,
                        "max_slippage_bps": BUY_SLIPPAGE_BPS,
                    })
                    order_mints.add(mint)
                    free -= amount + tx_fee
                    free_slots -= 1
        n.prev_real_quote = curve.real_quote_reserves

    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
