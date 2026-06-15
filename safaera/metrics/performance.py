"""Metricas de evaluacion a partir de la curva de equity y las operaciones."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from safaera.core.broker import Trade

# Periodos por anio segun timeframe (aproximado, para anualizar).
_PERIODS_PER_YEAR = {
    "1m": 525_600,
    "5m": 105_120,
    "15m": 35_040,
    "30m": 17_520,
    "1h": 8_760,
    "4h": 2_190,
    "1d": 365,
    "1w": 52,
}


@dataclass
class PerformanceReport:
    total_return: float
    cagr: float
    sharpe: float
    sortino: float
    max_drawdown: float
    volatility: float
    num_trades: int
    win_rate: float
    profit_factor: float
    avg_win: float
    avg_loss: float
    exposure: float
    final_equity: float

    def as_dict(self) -> dict[str, float]:
        return self.__dict__.copy()

    def render(self) -> str:
        pct = lambda x: f"{x * 100:.2f}%"
        rows = [
            ("Retorno total", pct(self.total_return)),
            ("CAGR", pct(self.cagr)),
            ("Sharpe", f"{self.sharpe:.2f}"),
            ("Sortino", f"{self.sortino:.2f}"),
            ("Max drawdown", pct(self.max_drawdown)),
            ("Volatilidad (anual)", pct(self.volatility)),
            ("Operaciones", str(self.num_trades)),
            ("Win rate", pct(self.win_rate)),
            ("Profit factor", f"{self.profit_factor:.2f}"),
            ("Ganancia media", f"{self.avg_win:.2f}"),
            ("Perdida media", f"{self.avg_loss:.2f}"),
            ("Exposicion", pct(self.exposure)),
            ("Equity final", f"{self.final_equity:.2f}"),
        ]
        width = max(len(k) for k, _ in rows)
        return "\n".join(f"{k.ljust(width)} : {v}" for k, v in rows)


def _max_drawdown(equity: pd.Series) -> float:
    running_max = equity.cummax()
    drawdown = equity / running_max - 1.0
    return float(drawdown.min())


def evaluate(
    equity: pd.Series,
    trades: list[Trade],
    timeframe: str = "1h",
    risk_free: float = 0.0,
) -> PerformanceReport:
    """Calcula el informe de rendimiento.

    equity: curva de equity indexada por tiempo.
    trades: operaciones cerradas (ida y vuelta).
    timeframe: para anualizar Sharpe/volatilidad/CAGR.
    """
    if len(equity) < 2:
        raise ValueError("Curva de equity demasiado corta para evaluar.")

    ppy = _PERIODS_PER_YEAR.get(timeframe, 8_760)
    returns = equity.pct_change().dropna()

    total_return = float(equity.iloc[-1] / equity.iloc[0] - 1.0)

    n_periods = len(returns)
    years = n_periods / ppy if ppy else 0.0
    if years > 0 and equity.iloc[0] > 0:
        cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0
    else:
        cagr = 0.0

    mean_r = returns.mean()
    std_r = returns.std(ddof=1)
    volatility = float(std_r * np.sqrt(ppy)) if std_r > 0 else 0.0

    rf_per_period = risk_free / ppy
    excess = returns - rf_per_period
    if std_r > 0:
        sharpe = float(excess.mean() / std_r * np.sqrt(ppy))
    else:
        sharpe = 0.0

    downside = returns[returns < 0]
    dstd = downside.std(ddof=1) if len(downside) > 1 else 0.0
    sortino = float(mean_r / dstd * np.sqrt(ppy)) if dstd > 0 else 0.0

    max_dd = _max_drawdown(equity)

    # Metricas por operacion.
    pnls = np.array([t.pnl for t in trades], dtype=float)
    num_trades = len(pnls)
    wins = pnls[pnls > 0]
    losses = pnls[pnls < 0]
    win_rate = float(len(wins) / num_trades) if num_trades else 0.0
    gross_win = float(wins.sum())
    gross_loss = float(-losses.sum())
    profit_factor = gross_win / gross_loss if gross_loss > 0 else float("inf") if gross_win > 0 else 0.0
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(losses.mean()) if len(losses) else 0.0

    # Exposicion: fraccion de barras con la estrategia en mercado, aproximada
    # por las barras en que el equity difiere de una linea plana de cash.
    exposure = float((returns != 0).mean()) if n_periods else 0.0

    return PerformanceReport(
        total_return=total_return,
        cagr=float(cagr),
        sharpe=sharpe,
        sortino=sortino,
        max_drawdown=max_dd,
        volatility=volatility,
        num_trades=num_trades,
        win_rate=win_rate,
        profit_factor=profit_factor,
        avg_win=avg_win,
        avg_loss=avg_loss,
        exposure=exposure,
        final_equity=float(equity.iloc[-1]),
    )
