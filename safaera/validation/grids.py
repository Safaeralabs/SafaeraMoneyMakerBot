"""Rejillas de parametros por defecto para optimizar cada estrategia.

Deliberadamente modestas: rejillas enormes invitan al sobreajuste (cuantas mas
combinaciones pruebas, mas facil es que una destaque por puro azar).
"""

PARAM_GRIDS: dict[str, dict[str, list]] = {
    "sma_crossover": {"fast": [10, 20, 30, 50], "slow": [50, 100, 150, 200]},
    "macd": {"fast": [8, 12], "slow": [21, 26], "signal": [9]},
    "rsi": {"period": [7, 14, 21], "oversold": [25, 30], "overbought": [70, 75]},
    "bollinger": {"period": [14, 20, 30], "num_std": [2.0, 2.5, 3.0]},
    "breakout": {"entry": [10, 20, 30, 55], "exit_period": [5, 10, 20]},
    "momentum": {"period": [30, 60, 90, 120, 180]},
    "buy_and_hold": {},
    "dca": {"every": [7, 14, 30], "installments": [6, 12, 24]},
}
