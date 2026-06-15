"""Walk-forward analysis: el estandar de oro de la validacion.

Ventana de entrenamiento expansiva (anchored): en cada fold se re-optimizan los
parametros con TODOS los datos previos y se evaluan en el siguiente tramo, que
el optimizador no ha visto. Se encadenan los tramos out-of-sample (OOS) en una
unica curva de equity. Si el rendimiento medio in-sample (IS) es mucho mejor
que el OOS, la estrategia esta sobreajustada.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from safaera.core.broker import Trade
from safaera.metrics.performance import PerformanceReport, evaluate
from safaera.runner import run_strategy
from safaera.validation.optimize import optimize


@dataclass
class FoldResult:
    index: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp
    best_params: dict
    is_score: float  # score in-sample (entrenamiento)
    oos_score: float  # score out-of-sample (test)


@dataclass
class WalkForwardResult:
    metric: str
    folds: list[FoldResult]
    oos_equity: pd.Series  # curva OOS encadenada
    oos_report: PerformanceReport
    is_avg: float  # score medio in-sample
    oos_avg: float  # score medio out-of-sample

    @property
    def degradation(self) -> float:
        """IS - OOS. Positivo y grande = senal de sobreajuste."""
        return self.is_avg - self.oos_avg

    def render(self) -> str:
        lines = [
            f"{'Fold':<5}{'Test desde':<13}{'Test hasta':<13}{'IS':>8}{'OOS':>8}  Params",
            "-" * 78,
        ]
        for f in self.folds:
            lines.append(
                f"{f.index:<5}{str(f.test_start.date()):<13}{str(f.test_end.date()):<13}"
                f"{f.is_score:>8.2f}{f.oos_score:>8.2f}  {f.best_params}"
            )
        lines.append("-" * 78)
        lines.append(f"Media IS={self.is_avg:.2f}  Media OOS={self.oos_avg:.2f}  "
                     f"Degradacion={self.degradation:.2f}")
        lines.append(f"OOS encadenado: retorno={self.oos_report.total_return * 100:.1f}%  "
                     f"Sharpe={self.oos_report.sharpe:.2f}  "
                     f"MaxDD={self.oos_report.max_drawdown * 100:.1f}%")
        return "\n".join(lines)


def _stitch(curves: list[pd.Series], base: float) -> pd.Series:
    """Encadena curvas de equity por composicion de retornos relativos."""
    pieces = []
    current = base
    for c in curves:
        if len(c) == 0 or c.iloc[0] == 0:
            continue
        scaled = c / c.iloc[0] * current
        pieces.append(scaled)
        current = scaled.iloc[-1]
    if not pieces:
        return pd.Series(dtype=float)
    return pd.concat(pieces)


def walk_forward(
    strategy_name: str,
    df: pd.DataFrame,
    symbol: str,
    grid: dict[str, list],
    metric: str = "sharpe",
    n_folds: int = 5,
    initial_train: float = 0.5,
    timeframe: str = "1d",
    cash: float = 10_000.0,
    fee: float = 0.001,
    slippage: float = 0.0005,
) -> WalkForwardResult:
    if not 0.0 < initial_train < 1.0:
        raise ValueError("initial_train debe estar en (0, 1)")
    n = len(df)
    train_end0 = int(n * initial_train)
    fold_size = (n - train_end0) // n_folds
    if fold_size < 2:
        raise ValueError("Datos insuficientes para ese n_folds / initial_train")

    bt = dict(timeframe=timeframe, cash=cash, fee=fee, slippage=slippage)
    folds: list[FoldResult] = []
    oos_curves: list[pd.Series] = []
    oos_trades: list[Trade] = []
    is_scores: list[float] = []
    oos_scores: list[float] = []

    for i in range(n_folds):
        ts = train_end0 + i * fold_size
        te = n if i == n_folds - 1 else train_end0 + (i + 1) * fold_size
        train_df = df.iloc[:ts]
        test_df = df.iloc[ts:te]
        if len(test_df) < 2:
            continue

        opt = optimize(strategy_name, train_df, symbol, grid, metric, **bt)
        test_out = run_strategy(strategy_name, test_df, symbol, params=opt.best_params, **bt)
        oos_score = float(getattr(test_out.report, metric))

        folds.append(
            FoldResult(
                index=i + 1,
                train_start=train_df.index[0],
                train_end=train_df.index[-1],
                test_start=test_df.index[0],
                test_end=test_df.index[-1],
                best_params=opt.best_params,
                is_score=opt.best_score,
                oos_score=oos_score,
            )
        )
        oos_curves.append(test_out.result.equity_curve)
        oos_trades.extend(test_out.result.trades)
        is_scores.append(opt.best_score)
        oos_scores.append(oos_score)

    oos_equity = _stitch(oos_curves, cash)
    oos_report = evaluate(oos_equity, oos_trades, timeframe=timeframe)
    finite_is = [s for s in is_scores if s != float("-inf")]
    return WalkForwardResult(
        metric=metric,
        folds=folds,
        oos_equity=oos_equity,
        oos_report=oos_report,
        is_avg=sum(finite_is) / len(finite_is) if finite_is else 0.0,
        oos_avg=sum(oos_scores) / len(oos_scores) if oos_scores else 0.0,
    )
