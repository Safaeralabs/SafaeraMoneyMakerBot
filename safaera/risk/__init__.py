"""Capa de RIESGO: traduce intencion en tamano y protege cada posicion.

- sizing: cuanto comprar (fraccion fija, objetivo de volatilidad, riesgo fijo).
- RiskManager: envuelve el broker para imponer stop-loss, take-profit y un
  techo de exposicion, sin tocar la estrategia ni el broker.
"""

from safaera.risk.sizing import fixed_fraction_qty, risk_based_qty, volatility_target_qty
from safaera.risk.manager import RiskManager

__all__ = [
    "fixed_fraction_qty",
    "risk_based_qty",
    "volatility_target_qty",
    "RiskManager",
]
