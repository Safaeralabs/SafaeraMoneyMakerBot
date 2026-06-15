"""Momentum (Rate of Change): largo si el retorno de `period` barras es positivo."""

from __future__ import annotations

import pandas as pd

from safaera.core.strategy import Context, Strategy
from safaera.indicators import roc


class Momentum(Strategy):
    name = "momentum"

    def __init__(self, period: int = 90, allocation: float = 1.0):
        self.period = period
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(self.period + 2)
        if len(df) < self.period + 1:
            return
        value = roc(df["close"], self.period).iloc[-1]
        if pd.isna(value):
            return
        if value > 0 and ctx.position.qty <= 0:
            ctx.target_percent(self.allocation, tag="mom_long")
        elif value < 0 and ctx.position.qty > 0:
            ctx.close(tag="mom_exit")
