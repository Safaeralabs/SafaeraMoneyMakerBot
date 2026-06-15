"""Bucle de ejecucion en vivo (paper/real).

Espeja el orden del backtest para que la estrategia se comporte igual:
  1. ejecutar ordenes pendientes (emitidas en la barra anterior),
  2. marcar el precio al cierre de la barra,
  3. anadir la barra al historico y llamar a on_bar (que puede emitir ordenes).

La ultima vela que devuelve el exchange esta EN CURSO; solo operamos sobre velas
ya CERRADAS (la penultima), igual que en backtest no se mira el futuro.
"""

from __future__ import annotations

import time
from typing import Callable

from safaera.core.strategy import Context, Strategy
from safaera.core.types import Bar
from safaera.exchange.connection import ExchangeClient


def _to_bar(row: list[float], symbol: str) -> Bar:
    return Bar(
        timestamp=int(row[0]),
        open=float(row[1]),
        high=float(row[2]),
        low=float(row[3]),
        close=float(row[4]),
        volume=float(row[5]),
        symbol=symbol,
    )


class LiveRunner:
    def __init__(
        self,
        strategy: Strategy,
        broker,  # SimulatedBroker o LiveBroker (mismo interfaz)
        client: ExchangeClient,
        symbol: str,
        timeframe: str = "1m",
        warmup: int = 200,
    ):
        self.strategy = strategy
        self.broker = broker
        self.client = client
        self.symbol = symbol
        self.timeframe = timeframe
        self.warmup = warmup
        self.ctx = Context(broker, symbol)
        self._last_ts: int = 0

    def warm_up(self) -> None:
        """Precarga historico (velas cerradas) para que los indicadores arranquen
        calientes. No opera ni llama a on_bar."""
        rows = self.client.fetch_ohlcv(self.symbol, self.timeframe, limit=self.warmup)
        closed = rows[:-1]  # la ultima esta en curso
        for row in closed:
            bar = _to_bar(row, self.symbol)
            self.ctx._push_bar(bar)
            self._last_ts = bar.timestamp
        if closed:
            self.broker.mark(self.ctx.bar.close)

    def _wait_next_closed_bar(self, poll: float, should_stop) -> Bar | None:
        while not (should_stop and should_stop()):
            rows = self.client.fetch_ohlcv(self.symbol, self.timeframe, limit=3)
            if len(rows) >= 2:
                closed = rows[-2]  # penultima = ultima cerrada
                if int(closed[0]) > self._last_ts:
                    return _to_bar(closed, self.symbol)
            time.sleep(poll)
        return None  # parada solicitada

    def run(
        self,
        max_bars: int | None = None,
        poll: float = 3.0,
        on_bar: Callable[["LiveRunner", Bar], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> None:
        self.warm_up()
        self.strategy.on_start(self.ctx)
        count = 0
        while not (should_stop and should_stop()):
            bar = self._wait_next_closed_bar(poll, should_stop)
            if bar is None:
                break
            self.broker.process_pending(bar)  # ejecuta lo emitido en la barra previa
            self.broker.mark(bar.close)
            self.ctx._push_bar(bar)
            self.strategy.on_bar(self.ctx)
            self._last_ts = bar.timestamp
            count += 1
            if on_bar:
                on_bar(self, bar)
            if max_bars is not None and count >= max_bars:
                break
        self.strategy.on_finish(self.ctx)

    def status(self) -> str:
        pos = self.broker.position
        return (
            f"precio={self._last_price():.2f}  pos={pos.qty:.6f} {self.broker.base if hasattr(self.broker,'base') else ''}  "
            f"cash={self.broker.cash:.2f}  equity={self.broker.equity:.2f}  ops={len(self.broker.trades)}"
        )

    def _last_price(self) -> float:
        return self.ctx.bar.close if self.ctx.bar else 0.0
