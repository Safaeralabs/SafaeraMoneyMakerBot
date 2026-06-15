"""RSI: reversion a la media. Compra sobrevendido, vende sobrecomprado."""

from __future__ import annotations

import pandas as pd

from safaera.core.strategy import Context, Strategy
from safaera.indicators import rsi


class RsiReversion(Strategy):
    name = "rsi"

    def __init__(
        self,
        period: int = 14,
        oversold: float = 30.0,
        overbought: float = 70.0,
        allocation: float = 1.0,
    ):
        self.period = period
        self.oversold = oversold
        self.overbought = overbought
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(self.period * 6)
        if len(df) < self.period + 1:
            return
        value = rsi(df["close"], self.period).iloc[-1]
        if pd.isna(value):
            return
        if value < self.oversold and ctx.position.qty <= 0:
            ctx.target_percent(self.allocation, tag="rsi_buy")
        elif value > self.overbought and ctx.position.qty > 0:
            ctx.close(tag="rsi_sell")
