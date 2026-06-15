"""Broker en vivo: mismo interfaz que SimulatedBroker, ejecucion real.

Las estrategias hablan con el broker via Context, asi que la MISMA estrategia
que backtesteamos corre en paper/live sin cambios. La diferencia: aqui las
ordenes se mandan al exchange (testnet o real) en vez de simularse.

Contabilidad: usa PositionAccount con alcance de ESTRATEGIA (parte de un
`cash` inicial dado y se actualiza con los fills reales). No refleja el balance
total de la cuenta del exchange, que puede tener otros activos preexistentes;
asi el PnL medido es el de la estrategia, comparable con el backtest.
"""

from __future__ import annotations

import time

from safaera.core.account import PositionAccount, Trade
from safaera.core.types import Bar, Fill, Order, OrderSide
from safaera.exchange.connection import ExchangeClient


class LiveBroker:
    def __init__(
        self,
        client: ExchangeClient,
        symbol: str,
        cash: float = 10_000.0,
        fee_rate: float = 0.001,
    ):
        self.client = client
        self.symbol = symbol
        self.base, self.quote = symbol.split("/")
        self.fee_rate = fee_rate

        self._account = PositionAccount(cash, symbol)
        self._pending: list[Order] = []
        self.fills: list[Fill] = []
        self._last_price: float = 0.0

    # --- estado contable (mismo interfaz que SimulatedBroker) ---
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

    def mark(self, price: float) -> None:
        self._last_price = price

    # --- API usada por el runner ---
    def process_pending(self, bar: Bar | None = None) -> None:
        if not self._pending:
            return
        for order in self._pending:
            self._execute(order)
        self._pending.clear()

    # --- interno ---
    def _execute(self, order: Order) -> Fill:
        side = "buy" if order.side is OrderSide.BUY else "sell"
        resp = self.client.create_market_order(self.symbol, side, order.qty)

        price = float(resp.get("average") or resp.get("price") or self._last_price)
        filled = float(resp.get("filled") or order.qty)
        ts = int(resp.get("timestamp") or time.time() * 1000)
        # Comision: usamos una estimacion consistente con el backtest. La fee
        # real del exchange puede venir en otra moneda (BNB, base) y complica la
        # contabilidad en quote; para evaluar la estrategia basta esta estimacion.
        fee = price * filled * self.fee_rate

        fill = Fill(timestamp=ts, side=order.side, qty=filled, price=price, fee=fee, tag=order.tag)
        self._account.apply_fill(fill)
        self.fills.append(fill)
        return fill
