"""DCA (Dollar Cost Averaging): benchmark realista del inversor medio.

Reparte el capital inicial en `installments` compras iguales, una cada `every`
barras. No vende: solo acumula. Sirve para comparar si una estrategia activa
bate a "ir comprando poco a poco".
"""

from __future__ import annotations

from safaera.core.strategy import Context, Strategy


class DCA(Strategy):
    name = "dca"

    def __init__(self, every: int = 7, installments: int = 12):
        self.every = every
        self.installments = installments
        self._budget: float | None = None
        self._done = 0
        self._bar = 0

    def on_bar(self, ctx: Context) -> None:
        if self._budget is None:
            self._budget = ctx.cash
        if self._done >= self.installments:
            return
        if self._bar % self.every == 0 and ctx.bar is not None:
            spend = self._budget / self.installments
            qty = spend / ctx.bar.close
            if qty > 0:
                ctx.buy(qty, tag="dca")
                self._done += 1
        self._bar += 1
