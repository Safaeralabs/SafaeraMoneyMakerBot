"""Tipos de datos fundamentales compartidos entre backtest, paper y live."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


@dataclass(frozen=True)
class Bar:
    """Una vela OHLCV. timestamp en milisegundos epoch (UTC)."""

    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    symbol: str = ""


@dataclass
class Order:
    """Orden emitida por una estrategia, pendiente de ejecucion."""

    side: OrderSide
    qty: float
    type: OrderType = OrderType.MARKET
    limit_price: float | None = None
    # Etiqueta libre para rastrear la intencion (ej. "entry", "stop").
    tag: str = ""


@dataclass
class Fill:
    """Ejecucion real de una orden, con costes aplicados."""

    timestamp: int
    side: OrderSide
    qty: float
    price: float
    fee: float
    tag: str = ""


@dataclass
class Position:
    """Posicion neta sobre un simbolo. qty>0 largo, qty<0 corto, 0 plano."""

    symbol: str = ""
    qty: float = 0.0
    avg_price: float = 0.0
    fills: list[Fill] = field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.qty != 0.0

    def market_value(self, price: float) -> float:
        return self.qty * price

    def unrealized_pnl(self, price: float) -> float:
        return (price - self.avg_price) * self.qty
