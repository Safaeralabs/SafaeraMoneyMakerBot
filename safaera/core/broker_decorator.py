"""Base para envolver un broker sin cambiar su interfaz (patron decorador).

RiskManager y SafetyManager heredan de aqui: reenvian todo al broker interno y
solo sobrescriben lo que necesitan (normalmente submit y/o mark). Asi se pueden
apilar: Estrategia -> Risk -> Safety -> Broker, y cada capa ve el mismo interfaz.
"""

from __future__ import annotations

from safaera.core.types import Bar, Order, OrderSide


class BrokerDecorator:
    def __init__(self, inner):
        self.inner = inner

    # --- estado: se reenvia al broker interno ---
    @property
    def symbol(self):
        return self.inner.symbol

    @property
    def position(self):
        return self.inner.position

    @property
    def cash(self) -> float:
        return self.inner.cash

    @property
    def equity(self) -> float:
        return self.inner.equity

    @property
    def trades(self):
        return self.inner.trades

    @property
    def fills(self):
        return self.inner.fills

    @property
    def initial_cash(self) -> float:
        return self.inner.initial_cash

    # --- acciones: por defecto se reenvian tal cual ---
    def submit(self, order: Order) -> Order:
        return self.inner.submit(order)

    def process_pending(self, bar: Bar | None = None) -> None:
        return self.inner.process_pending(bar)

    def mark(self, price: float) -> None:
        return self.inner.mark(price)

    # --- utilidad compartida ---
    def _is_entry(self, order: Order) -> bool:
        """True si la orden ABRE o AUMENTA la posicion (no si la reduce/cierra).

        Las capas de riesgo/seguridad nunca deben bloquear un cierre: reducir
        exposicion siempre debe poder ejecutarse.
        """
        pos_qty = self.inner.position.qty
        if pos_qty == 0:
            return True
        order_sign = 1 if order.side is OrderSide.BUY else -1
        pos_sign = 1 if pos_qty > 0 else -1
        return order_sign == pos_sign
