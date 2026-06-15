"""Construye las capas de proteccion (risk/safety) como wrappers de broker.

Reutilizable por el dashboard y, si se quiere, por la CLI. Devuelve la lista de
wrappers (para pasar a engine.run / run_strategy) y un dict con los managers
creados, para poder inspeccionar sus .events despues.
"""

from __future__ import annotations


def make_wrappers(
    stop_loss: float | None = None,
    take_profit: float | None = None,
    max_exposure: float | None = None,
    cooldown: int = 1,
    max_drawdown: float | None = None,
    max_orders: int | None = None,
    orders_window: int = 60,
):
    from safaera.risk import RiskManager
    from safaera.safety import SafetyManager

    wrappers = []
    managers: dict = {}

    if max_drawdown is not None or max_orders is not None:
        def safety_factory(b):
            m = SafetyManager(b, max_drawdown=max_drawdown,
                              max_orders_per_window=max_orders, window_bars=orders_window)
            managers["safety"] = m
            return m
        wrappers.append(safety_factory)  # mas interno

    if any(v is not None for v in (stop_loss, take_profit, max_exposure)):
        def risk_factory(b):
            m = RiskManager(b, stop_loss=stop_loss, take_profit=take_profit,
                           max_exposure=max_exposure, cooldown=cooldown)
            managers["risk"] = m
            return m
        wrappers.append(risk_factory)  # mas externo

    return wrappers, managers
