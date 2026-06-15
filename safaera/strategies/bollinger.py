"""Bandas de Bollinger.

Dos modos:
  - "reversion" (por defecto): compra al tocar la banda inferior, sale al
    volver a la media.
  - "breakout": compra al romper la banda superior, sale al volver a la media.
"""

from __future__ import annotations

import pandas as pd

from safaera.core.strategy import Context, Strategy
from safaera.indicators import bollinger


class BollingerBands(Strategy):
    name = "bollinger"

    def __init__(
        self,
        period: int = 20,
        num_std: float = 2.0,
        mode: str = "reversion",
        allocation: float = 1.0,
    ):
        if mode not in ("reversion", "breakout"):
            raise ValueError("mode debe ser 'reversion' o 'breakout'")
        self.period = period
        self.num_std = num_std
        self.mode = mode
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(self.period * 3)
        if len(df) < self.period:
            return
        mid, upper, lower = bollinger(df["close"], self.period, self.num_std)
        price = df["close"].iloc[-1]
        m, u, l = mid.iloc[-1], upper.iloc[-1], lower.iloc[-1]
        if pd.isna(m):
            return

        if self.mode == "reversion":
            if price <= l and ctx.position.qty <= 0:
                ctx.target_percent(self.allocation, tag="bb_buy")
            elif price >= m and ctx.position.qty > 0:
                ctx.close(tag="bb_exit")
        else:  # breakout
            if price >= u and ctx.position.qty <= 0:
                ctx.target_percent(self.allocation, tag="bb_break")
            elif price <= m and ctx.position.qty > 0:
                ctx.close(tag="bb_exit")
