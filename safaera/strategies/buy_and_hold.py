"""Comprar y mantener: referencia (benchmark) para comparar estrategias."""

from __future__ import annotations

from safaera.core.strategy import Context, Strategy


class BuyAndHold(Strategy):
    name = "buy_and_hold"

    def __init__(self, allocation: float = 1.0):
        self.allocation = allocation
        self._entered = False

    def on_bar(self, ctx: Context) -> None:
        if not self._entered:
            ctx.target_percent(self.allocation, tag="bnh_entry")
            self._entered = True
