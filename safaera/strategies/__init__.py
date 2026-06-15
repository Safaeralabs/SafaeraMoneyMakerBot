"""Registro de estrategias disponibles por nombre (para la CLI y comparativas).

El "brain" del sistema: cada estrategia solo decide la INTENCION (largo/fuera).
El tamano y la ejecucion seran responsabilidad de los modulos risk/safety.
"""

from safaera.strategies.bollinger import BollingerBands
from safaera.strategies.breakout import Breakout
from safaera.strategies.buy_and_hold import BuyAndHold
from safaera.strategies.dca import DCA
from safaera.strategies.macd import MacdTrend
from safaera.strategies.momentum import Momentum
from safaera.strategies.rsi import RsiReversion
from safaera.strategies.sma_crossover import SmaCrossover

REGISTRY = {
    # Seguimiento de tendencia / momentum
    "sma_crossover": SmaCrossover,
    "macd": MacdTrend,
    "breakout": Breakout,
    "momentum": Momentum,
    # Reversion a la media
    "rsi": RsiReversion,
    "bollinger": BollingerBands,
    # Benchmarks
    "buy_and_hold": BuyAndHold,
    "dca": DCA,
}

__all__ = [
    "REGISTRY",
    "SmaCrossover",
    "MacdTrend",
    "Breakout",
    "Momentum",
    "RsiReversion",
    "BollingerBands",
    "BuyAndHold",
    "DCA",
]
