"""SafetyManager: circuit breakers y vetos a nivel de sistema.

Verificaciones:
  - max_drawdown: si el equity cae mas de X% desde su maximo, HALT (frena nuevas
    entradas; los cierres siguen permitidos).
  - max_orders_per_window: limita ordenes en una ventana de barras (anti runaway
    / fat-finger).
  - kill switch: halt()/resume() manual.
  - cordura: rechaza ordenes con precio/cantidad invalidos.
"""

from __future__ import annotations

from dataclasses import dataclass

from safaera.core.broker_decorator import BrokerDecorator
from safaera.core.types import Order


@dataclass
class SafetyEvent:
    kind: str  # "halt_drawdown" | "rate_limit" | "kill_switch" | "sanity" | "veto"
    detail: str


class SafetyManager(BrokerDecorator):
    def __init__(
        self,
        inner,
        max_drawdown: float | None = None,    # 0.25 = frenar si DD supera 25%
        max_orders_per_window: int | None = None,
        window_bars: int = 60,
    ):
        super().__init__(inner)
        self.max_drawdown = max_drawdown
        self.max_orders_per_window = max_orders_per_window
        self.window_bars = window_bars

        self._peak: float = inner.equity if inner.equity > 0 else inner.initial_cash
        self._halted: bool = False
        self._killed: bool = False
        self._bar: int = 0
        self._order_bars: list[int] = []
        self.events: list[SafetyEvent] = []

    @property
    def halted(self) -> bool:
        return self._halted or self._killed

    # --- control manual ---
    def kill(self) -> None:
        self._killed = True
        self.events.append(SafetyEvent("kill_switch", "trading detenido manualmente"))

    def resume(self) -> None:
        self._killed = False
        self._halted = False

    # --- ciclo ---
    def mark(self, price: float) -> None:
        self.inner.mark(price)
        eq = self.inner.equity
        if eq > self._peak:
            self._peak = eq
        if self.max_drawdown is not None and self._peak > 0 and not self._halted:
            dd = eq / self._peak - 1.0
            if dd <= -self.max_drawdown:
                self._halted = True
                self.events.append(SafetyEvent(
                    "halt_drawdown", f"drawdown {dd * 100:.1f}% >= limite {self.max_drawdown * 100:.0f}%"))
        self._bar += 1

    def submit(self, order: Order) -> Order:
        # Cordura: precio/cantidad invalidos.
        if order.qty != order.qty or order.qty < 0:  # NaN o negativo
            self.events.append(SafetyEvent("sanity", f"qty invalida: {order.qty}"))
            return order

        is_entry = self._is_entry(order)
        # Los cierres SIEMPRE pasan (reducir riesgo nunca se veta).
        if is_entry:
            if self.halted:
                self.events.append(SafetyEvent("veto", "entrada vetada: sistema detenido"))
                return order
            if self._rate_limited():
                self.events.append(SafetyEvent("rate_limit", "demasiadas ordenes en la ventana"))
                return order

        result = self.inner.submit(order)
        if order.qty > 0:
            self._order_bars.append(self._bar)
        return result

    # --- interno ---
    def _rate_limited(self) -> bool:
        if self.max_orders_per_window is None:
            return False
        cutoff = self._bar - self.window_bars
        recent = [b for b in self._order_bars if b >= cutoff]
        self._order_bars = recent
        return len(recent) >= self.max_orders_per_window
