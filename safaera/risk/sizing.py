"""Dimensionamiento de posicion (position sizing). Funciones puras.

El sizing suele importar mas que la senal de entrada: dos traders con la misma
estrategia pero distinto tamano por operacion obtienen resultados muy distintos.
"""

from __future__ import annotations


def fixed_fraction_qty(equity: float, price: float, fraction: float = 1.0) -> float:
    """Invierte una fraccion fija del equity. fraction=1.0 => todo dentro."""
    if price <= 0:
        return 0.0
    return max(0.0, equity * fraction) / price


def risk_based_qty(
    equity: float, price: float, stop_distance_pct: float, risk_per_trade: float = 0.01
) -> float:
    """Tamano tal que, si salta el stop, se pierde `risk_per_trade` del equity.

    Ej: equity=10000, risk_per_trade=0.01 (1% = 100$), stop a 5% (stop_distance_pct
    =0.05): perder 100$ con un movimiento del 5% => exponer 2000$ => qty=2000/price.
    Es la forma profesional de dimensionar: el riesgo por operacion es constante.
    """
    if price <= 0 or stop_distance_pct <= 0:
        return 0.0
    risk_amount = equity * risk_per_trade
    position_value = risk_amount / stop_distance_pct
    return position_value / price


def volatility_target_qty(
    equity: float, price: float, atr: float, risk_per_trade: float = 0.01, atr_mult: float = 2.0
) -> float:
    """Dimensiona por volatilidad: usa el ATR como distancia de stop implicita.

    Cuanto mas volatil el activo (ATR alto), menor el tamano, para mantener
    constante el riesgo monetario por operacion.
    """
    if price <= 0 or atr <= 0:
        return 0.0
    stop_distance_pct = (atr * atr_mult) / price
    return risk_based_qty(equity, price, stop_distance_pct, risk_per_trade)
