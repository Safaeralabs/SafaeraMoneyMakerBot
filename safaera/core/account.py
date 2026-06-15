"""Contabilidad de caja, posicion neta y PnL realizado a partir de fills.

Compartida por el broker simulado (backtest) y el broker live (paper/real): la
diferencia entre ambos es DE DONDE salen los fills (simulados vs ejecucion real
en el exchange), no como se contabilizan. Centralizarlo aqui garantiza que el
PnL se calcule igual en backtest y en vivo.
"""

from __future__ import annotations

from dataclasses import dataclass

from safaera.core.types import Fill, OrderSide, Position


@dataclass
class Trade:
    """Operacion de ida y vuelta cerrada (para metricas de acierto)."""

    symbol: str
    entry_time: int
    exit_time: int
    qty: float
    entry_price: float
    exit_price: float
    pnl: float
    return_pct: float


class PositionAccount:
    def __init__(self, cash: float, symbol: str = ""):
        self.initial_cash = cash
        self.cash = cash
        self.position = Position(symbol=symbol)
        self.trades: list[Trade] = []
        self._entry_time: int = 0

    def equity(self, last_price: float) -> float:
        return self.cash + self.position.market_value(last_price)

    def apply_fill(self, fill: Fill) -> None:
        pos = self.position
        signed_qty = fill.qty if fill.side is OrderSide.BUY else -fill.qty

        # Movimiento de caja: comprar resta, vender suma; la comision siempre resta.
        self.cash -= fill.price * signed_qty
        self.cash -= fill.fee

        old_qty = pos.qty
        new_qty = old_qty + signed_qty

        opening_or_adding = old_qty == 0 or (old_qty > 0) == (signed_qty > 0)
        if opening_or_adding:
            if old_qty == 0:
                self._entry_time = fill.timestamp
            if new_qty != 0:
                pos.avg_price = (
                    pos.avg_price * old_qty + fill.price * signed_qty
                ) / new_qty
        else:
            # Se reduce, cierra o invierte la posicion: realizamos PnL.
            closed = min(abs(signed_qty), abs(old_qty))
            direction = 1.0 if old_qty > 0 else -1.0
            pnl = (fill.price - pos.avg_price) * closed * direction
            cost_basis = pos.avg_price * closed
            self.trades.append(
                Trade(
                    symbol=pos.symbol,
                    entry_time=self._entry_time,
                    exit_time=fill.timestamp,
                    qty=closed * direction,
                    entry_price=pos.avg_price,
                    exit_price=fill.price,
                    pnl=pnl,
                    return_pct=pnl / cost_basis if cost_basis else 0.0,
                )
            )
            if new_qty == 0:
                pos.avg_price = 0.0
            elif (new_qty > 0) != (old_qty > 0):
                pos.avg_price = fill.price
                self._entry_time = fill.timestamp

        pos.qty = new_qty
