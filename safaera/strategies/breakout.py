"""Breakout de canal Donchian (estilo "Tortugas").

Compra al romper el maximo de las ultimas `entry` barras; sale al perder el
minimo de las ultimas `exit_period` barras.
"""

from __future__ import annotations

import pandas as pd

from safaera.core.strategy import Context, Strategy
from safaera.indicators import donchian


class Breakout(Strategy):
    name = "breakout"

    def __init__(self, entry: int = 20, exit_period: int = 10, allocation: float = 1.0):
        self.entry = entry
        self.exit_period = exit_period
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(max(self.entry, self.exit_period) + 2)
        if len(df) < max(self.entry, self.exit_period) + 1:
            return
        upper, _ = donchian(df["high"], df["low"], self.entry)
        _, lower = donchian(df["high"], df["low"], self.exit_period)
        price = df["close"].iloc[-1]
        up, lo = upper.iloc[-1], lower.iloc[-1]
        if pd.isna(up) or pd.isna(lo):
            return

        if price > up and ctx.position.qty <= 0:
            ctx.target_percent(self.allocation, tag="breakout_long")
        elif price < lo and ctx.position.qty > 0:
            ctx.close(tag="breakout_exit")
