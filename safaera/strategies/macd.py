"""MACD: seguimiento de tendencia. Entra cuando el histograma cruza a positivo."""

from __future__ import annotations

import pandas as pd

from safaera.core.strategy import Context, Strategy
from safaera.indicators import macd


class MacdTrend(Strategy):
    name = "macd"

    def __init__(
        self,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
        allocation: float = 1.0,
    ):
        if fast >= slow:
            raise ValueError("fast debe ser menor que slow")
        self.fast = fast
        self.slow = slow
        self.signal = signal
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history((self.slow + self.signal) * 4)
        if len(df) < self.slow + self.signal:
            return
        _, _, hist = macd(df["close"], self.fast, self.slow, self.signal)
        h_now, h_prev = hist.iloc[-1], hist.iloc[-2]
        if pd.isna(h_prev) or pd.isna(h_now):
            return

        crossed_up = h_prev <= 0 < h_now
        crossed_down = h_prev >= 0 > h_now
        if crossed_up and ctx.position.qty <= 0:
            ctx.target_percent(self.allocation, tag="macd_long")
        elif crossed_down and ctx.position.qty > 0:
            ctx.close(tag="macd_exit")
