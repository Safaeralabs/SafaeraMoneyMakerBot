"""API de estrategia basada en contexto.

El mismo objeto Strategy y la misma Context se usaran tanto en backtest como
en ejecucion en vivo: solo cambia la implementacion del broker que hay detras.
La estrategia NUNCA ve el futuro: en cada barra solo recibe datos hasta esa
barra (incluida) y las ordenes que emite se ejecutan en la barra siguiente.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import pandas as pd

from safaera.core.types import Bar, Order, OrderSide, OrderType, Position

if TYPE_CHECKING:
    from safaera.core.broker import SimulatedBroker


class Context:
    """Lo que la estrategia ve y manipula en cada barra.

    Es una fachada delgada sobre el broker. Acumula el historico de barras ya
    vistas para que la estrategia pueda calcular indicadores sin riesgo de
    lookahead.
    """

    def __init__(self, broker: "SimulatedBroker", symbol: str):
        self._broker = broker
        self.symbol = symbol
        self.bar: Bar | None = None
        self._history: list[Bar] = []

    # --- ciclo de vida (lo llama el motor, no la estrategia) ---
    def _push_bar(self, bar: Bar) -> None:
        self.bar = bar
        self._history.append(bar)

    # --- lectura de estado ---
    @property
    def position(self) -> Position:
        return self._broker.position

    @property
    def cash(self) -> float:
        return self._broker.cash

    @property
    def equity(self) -> float:
        return self._broker.equity

    def history(self, n: int | None = None) -> pd.DataFrame:
        """Historico de barras vistas hasta ahora como DataFrame.

        n=None devuelve todo. El indice es el timestamp (datetime UTC).
        """
        bars = self._history if n is None else self._history[-n:]
        if not bars:
            return pd.DataFrame(
                columns=["open", "high", "low", "close", "volume"]
            )
        df = pd.DataFrame(
            {
                "timestamp": [b.timestamp for b in bars],
                "open": [b.open for b in bars],
                "high": [b.high for b in bars],
                "low": [b.low for b in bars],
                "close": [b.close for b in bars],
                "volume": [b.volume for b in bars],
            }
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        return df.set_index("timestamp")

    # --- emision de ordenes (se ejecutan en la barra siguiente) ---
    def buy(self, qty: float, tag: str = "") -> Order:
        return self._broker.submit(
            Order(side=OrderSide.BUY, qty=abs(qty), type=OrderType.MARKET, tag=tag)
        )

    def sell(self, qty: float, tag: str = "") -> Order:
        return self._broker.submit(
            Order(side=OrderSide.SELL, qty=abs(qty), type=OrderType.MARKET, tag=tag)
        )

    def close(self, tag: str = "close") -> Order | None:
        """Cierra la posicion abierta (si la hay)."""
        pos = self.position
        if pos.qty > 0:
            return self.sell(pos.qty, tag=tag)
        if pos.qty < 0:
            return self.buy(-pos.qty, tag=tag)
        return None

    def target_percent(self, pct: float, tag: str = "rebalance") -> Order | None:
        """Ajusta la posicion para que valga `pct` (0..1) del equity actual.

        Util para sizing sencillo: target_percent(1.0) = todo dentro,
        target_percent(0.0) = todo fuera. Usa el precio de cierre actual como
        referencia (la ejecucion real sera en la apertura siguiente).
        """
        if self.bar is None:
            return None
        target_value = self.equity * pct
        target_qty = target_value / self.bar.close
        delta = target_qty - self.position.qty
        if abs(delta * self.bar.close) < 1e-9:
            return None
        if delta > 0:
            return self.buy(delta, tag=tag)
        return self.sell(-delta, tag=tag)


class Strategy(ABC):
    """Clase base de toda estrategia.

    Sobrescribe on_bar (obligatorio). Opcionalmente on_start / on_finish.
    Define parametros como atributos de instancia en __init__.
    """

    name: str = "strategy"

    def on_start(self, ctx: Context) -> None:  # noqa: B027 - hook opcional
        """Se llama una vez antes de la primera barra."""

    @abstractmethod
    def on_bar(self, ctx: Context) -> None:
        """Se llama en cada barra. Aqui decides y emites ordenes."""

    def on_finish(self, ctx: Context) -> None:  # noqa: B027 - hook opcional
        """Se llama una vez tras la ultima barra."""
