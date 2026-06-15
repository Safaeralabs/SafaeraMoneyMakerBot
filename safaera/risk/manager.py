"""RiskManager: capa de proteccion por posicion sobre el broker.

Modelo (coherente con el motor, sin lookahead): los stops se evaluan al CIERRE
de cada barra (en mark) y el cierre se ejecuta en la apertura de la siguiente.
Tras saltar un stop-loss se activa un `cooldown` que bloquea reentradas durante
N barras, para que la estrategia no vuelva a abrir inmediatamente.
"""

from __future__ import annotations

from dataclasses import dataclass

from safaera.core.broker_decorator import BrokerDecorator
from safaera.core.types import Order, OrderSide, OrderType


@dataclass
class RiskEvent:
    bar_price: float
    kind: str  # "stop_loss" | "take_profit" | "exposure_cap" | "cooldown_block"
    detail: str


class RiskManager(BrokerDecorator):
    def __init__(
        self,
        inner,
        stop_loss: float | None = None,    # 0.05 = cerrar si cae 5% desde la entrada
        take_profit: float | None = None,  # 0.10 = cerrar si sube 10%
        max_exposure: float | None = None,  # 1.0 = posicion <= 100% del equity
        cooldown: int = 1,                  # barras de bloqueo tras un stop-loss
    ):
        super().__init__(inner)
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.max_exposure = max_exposure
        self.cooldown = cooldown

        self._price: float = 0.0
        self._cooldown_left: int = 0
        self._exit_pending: bool = False
        self.events: list[RiskEvent] = []

    def submit(self, order: Order) -> Order:
        if self._is_entry(order):
            if self._cooldown_left > 0:
                self.events.append(RiskEvent(self._price, "cooldown_block",
                                             "entrada bloqueada tras stop-loss"))
                return order  # se descarta
            order = self._cap_exposure(order)
            if order.qty <= 0:
                return order
        return self.inner.submit(order)

    def mark(self, price: float) -> None:
        self.inner.mark(price)
        self._price = price
        if self._cooldown_left > 0:
            self._cooldown_left -= 1
        self._check_stops(price)

    # --- interno ---
    def _cap_exposure(self, order: Order) -> Order:
        if self.max_exposure is None or self._price <= 0:
            return order
        cap_value = self.max_exposure * self.inner.equity
        current_value = abs(self.inner.position.qty) * self._price
        room = cap_value - current_value
        if room <= 0:
            self.events.append(RiskEvent(self._price, "exposure_cap",
                                         "posicion en el techo de exposicion"))
            return Order(side=order.side, qty=0.0, type=order.type, tag=order.tag)
        max_qty = room / self._price
        if order.qty > max_qty:
            self.events.append(RiskEvent(self._price, "exposure_cap",
                                         f"qty recortada {order.qty:.6f}->{max_qty:.6f}"))
            return Order(side=order.side, qty=max_qty, type=order.type, tag=order.tag)
        return order

    def _check_stops(self, price: float) -> None:
        pos = self.inner.position
        if pos.qty == 0:
            self._exit_pending = False
            return
        if self._exit_pending:
            return  # ya hay un cierre encolado
        entry = pos.avg_price
        if entry <= 0:
            return
        long = pos.qty > 0
        change = (price - entry) / entry if long else (entry - price) / entry

        if self.stop_loss is not None and change <= -self.stop_loss:
            self._queue_close(pos, "stop_loss", f"{change * 100:.1f}% desde entrada")
            self._cooldown_left = self.cooldown
        elif self.take_profit is not None and change >= self.take_profit:
            self._queue_close(pos, "take_profit", f"{change * 100:.1f}% desde entrada")

    def _queue_close(self, pos, kind: str, detail: str) -> None:
        side = OrderSide.SELL if pos.qty > 0 else OrderSide.BUY
        close = Order(side=side, qty=abs(pos.qty), type=OrderType.MARKET, tag=kind)
        self.inner.submit(close)  # los cierres NO pasan por el filtro de entrada
        self._exit_pending = True
        self.events.append(RiskEvent(self._price, kind, detail))
