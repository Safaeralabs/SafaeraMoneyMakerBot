"""Busqueda en rejilla (grid search) de parametros de una estrategia.

Todas nuestras metricas siguen "mas grande = mejor" (incluido max_drawdown, que
es negativo: -0.2 > -0.6), asi que ordenamos siempre de forma descendente.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import pandas as pd

from safaera.runner import run_strategy


def expand_grid(grid: dict[str, list]) -> list[dict]:
    """Convierte {'fast':[10,20], 'slow':[50]} en [{'fast':10,'slow':50}, ...].

    Una rejilla vacia produce una unica combinacion vacia (params por defecto).
    """
    if not grid:
        return [{}]
    keys = list(grid)
    return [dict(zip(keys, vals)) for vals in product(*(grid[k] for k in keys))]


@dataclass
class OptimizeResult:
    best_params: dict
    best_score: float
    metric: str
    table: pd.DataFrame  # todas las combinaciones con su score, desc

    def render(self, top: int = 10) -> str:
        return self.table.head(top).to_string(index=False)


def optimize(
    strategy_name: str,
    df: pd.DataFrame,
    symbol: str,
    grid: dict[str, list],
    metric: str = "sharpe",
    timeframe: str = "1d",
    cash: float = 10_000.0,
    fee: float = 0.001,
    slippage: float = 0.0005,
) -> OptimizeResult:
    combos = expand_grid(grid)
    results: list[tuple[dict, float]] = []
    for params in combos:
        try:
            out = run_strategy(
                strategy_name, df, symbol, timeframe=timeframe,
                cash=cash, fee=fee, slippage=slippage, params=params,
            )
            score = float(getattr(out.report, metric))
        except Exception:  # noqa: BLE001 - combos invalidos (p.ej. fast>=slow)
            score = float("-inf")
        results.append((params, score))

    results.sort(key=lambda r: r[1], reverse=True)
    best_params, best_score = results[0]
    table = pd.DataFrame([{**p, metric: s} for p, s in results])
    return OptimizeResult(best_params, best_score, metric, table)
