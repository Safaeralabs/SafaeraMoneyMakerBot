"""Orquestador: ata datos + estrategia + motor + metricas en una sola llamada.

Lo usan tanto la CLI como el dashboard para no duplicar logica.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from safaera.core.engine import BacktestEngine, BacktestResult
from safaera.data.feed import bars_from_df
from safaera.metrics.performance import PerformanceReport, evaluate
from safaera.strategies import REGISTRY


@dataclass
class RunOutput:
    name: str
    result: BacktestResult
    report: PerformanceReport


def run_strategy(
    name: str,
    df: pd.DataFrame,
    symbol: str,
    timeframe: str = "1h",
    cash: float = 10_000.0,
    fee: float = 0.001,
    slippage: float = 0.0005,
    params: dict | None = None,
    wrappers=None,
) -> RunOutput:
    if name not in REGISTRY:
        raise KeyError(f"Estrategia desconocida: {name}. Disponibles: {list(REGISTRY)}")
    strategy = REGISTRY[name](**(params or {}))
    bars = bars_from_df(df, symbol)
    engine = BacktestEngine(cash=cash, fee_rate=fee, slippage=slippage)
    result = engine.run(strategy, bars, wrappers=wrappers)
    report = evaluate(result.equity_curve, result.trades, timeframe=timeframe)
    return RunOutput(name=name, result=result, report=report)
