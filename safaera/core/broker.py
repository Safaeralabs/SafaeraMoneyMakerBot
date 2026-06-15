"""Broker simulado para backtesting.

Modela cash, una posicion neta por simbolo, comisiones y slippage. Las ordenes
de mercado emitidas durante una barra se ejecutan en la APERTURA de la barra
siguiente; asi se evita el sesgo de anticipacion (lookahead).

La contabilidad (caja/posicion/PnL) vive en PositionAccount, compartida con el
broker live para que backtest y paper calculen el PnL de forma identica.
"""

from __future__ import annotations

from safaera.core.account import PositionAccount, Trade
from safaera.core.types import Bar, Fill, Order, OrderSide

__all__ = ["SimulatedBroker", "Trade"]


class SimulatedBroker:
    def __init__(
        self,
        cash: float = 10_000.0,
        fee_rate: float = 0.001,  # 0.1% por lado (taker tipico spot)
        slippage: float = 0.0005,  # 5 bps de deslizamiento por lado
        symbol: str = "",
    ):
        self.fee_rate = fee_rate
        self.slippage = slippage
        self.symbol = symbol

        self._account = PositionAccount(cash, symbol)
        self._pending: list[Order] = []
        self.fills: list[Fill] = []
        self._last_price: float = 0.0

    # --- estado contable (delegado en la cuenta) ---
    @property
    def initial_cash(self) -> float:
        return self._account.initial_cash

    @property
    def cash(self) -> float:
        return self._account.cash

    @property
    def position(self):
        return self._account.position

    @property
    def trades(self) -> list[Trade]:
        return self._account.trades

    @property
    def equity(self) -> float:
        return self._account.equity(self._last_price)

    # --- API usada por Context ---
    def submit(self, order: Order) -> Order:
        if order.qty > 0:
            self._pending.append(order)
        return order

    # --- API usada por el motor ---
    def process_pending(self, bar: Bar) -> None:
        """Ejecuta las ordenes encoladas a la apertura de `bar`."""
        if not self._pending:
            return
        for order in self._pending:
            self._execute(order, bar)
        self._pending.clear()

    def mark(self, price: float) -> None:
        self._last_price = price

    # --- interno ---
    def _execute(self, order: Order, bar: Bar) -> None:
        side_sign = 1.0 if order.side is OrderSide.BUY else -1.0
        price = bar.open * (1.0 + self.slippage * side_sign)
        fee = price * order.qty * self.fee_rate

        fill = Fill(
            timestamp=bar.timestamp,
            side=order.side,
            qty=order.qty,
            price=price,
            fee=fee,
            tag=order.tag,
        )
        self._account.apply_fill(fill)
        self.fills.append(fill)
