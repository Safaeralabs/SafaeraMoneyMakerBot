"""Cruce de medias moviles simples (SMA).

Largo cuando la SMA rapida cruza por encima de la lenta; cierra (o se pone
plano) cuando cruza por debajo. Estrategia de ejemplo, no consejo financiero.
"""

from __future__ import annotations

from safaera.core.strategy import Context, Strategy


class SmaCrossover(Strategy):
    name = "sma_crossover"

    def __init__(self, fast: int = 20, slow: int = 50, allocation: float = 1.0):
        if fast >= slow:
            raise ValueError("fast debe ser menor que slow")
        self.fast = fast
        self.slow = slow
        self.allocation = allocation

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(self.slow + 1)
        if len(df) < self.slow + 1:
            return

        close = df["close"]
        fast_now = close.tail(self.fast).mean()
        slow_now = close.tail(self.slow).mean()
        fast_prev = close.iloc[-(self.fast + 1):-1].mean()
        slow_prev = close.iloc[-(self.slow + 1):-1].mean()

        crossed_up = fast_prev <= slow_prev and fast_now > slow_now
        crossed_down = fast_prev >= slow_prev and fast_now < slow_now

        if crossed_up and ctx.position.qty <= 0:
            ctx.target_percent(self.allocation, tag="sma_long")
        elif crossed_down and ctx.position.qty > 0:
            ctx.close(tag="sma_exit")
