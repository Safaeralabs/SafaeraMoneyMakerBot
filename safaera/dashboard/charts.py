"""Constructores de graficos Plotly con estilo coherente."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from safaera.core.types import OrderSide
from safaera.dashboard import theme as T


def _style(fig: go.Figure, height: int | None = None, title: str | None = None) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=40 if title else 12, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(size=11)),
        hovermode="x unified",
        font=dict(size=12),
    )
    if title:
        fig.update_layout(title=dict(text=title, font=dict(size=14)))
    if height:
        fig.update_layout(height=height)
    fig.update_xaxes(gridcolor=T.GRID, zeroline=False)
    fig.update_yaxes(gridcolor=T.GRID, zeroline=False)
    return fig


def equity_curve(equity: pd.Series, name: str, benchmark: pd.Series | None = None) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=equity.index, y=equity.values, name=name,
                             line=dict(color=T.ACCENT, width=2.2),
                             fill="tozeroy", fillcolor="rgba(34,211,238,0.07)"))
    if benchmark is not None:
        fig.add_trace(go.Scatter(x=benchmark.index, y=benchmark.values, name="buy & hold",
                                 line=dict(color=T.BENCH, width=1.4, dash="dot")))
    return _style(fig, height=320, title="Curva de equity")


def price_with_trades(df: pd.DataFrame, fills, equity: pd.Series, risk_events=None) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.66, 0.34],
                        vertical_spacing=0.06,
                        subplot_titles=("Precio y operaciones", "Drawdown"))
    fig.add_trace(go.Scatter(x=df.index, y=df["close"], name="precio",
                             line=dict(color=T.BENCH, width=1.1)), row=1, col=1)

    if fills:
        f = pd.DataFrame({
            "t": [pd.to_datetime(x.timestamp, unit="ms", utc=True) for x in fills],
            "price": [x.price for x in fills],
            "side": [x.side for x in fills],
            "tag": [x.tag for x in fills],
        })
        buys = f[f["side"] == OrderSide.BUY]
        sells = f[f["side"] == OrderSide.SELL]
        fig.add_trace(go.Scatter(x=buys["t"], y=buys["price"], mode="markers", name="compra",
                                 marker=dict(color=T.GOOD, size=10, symbol="triangle-up",
                                             line=dict(color="#0f172a", width=1))), row=1, col=1)
        fig.add_trace(go.Scatter(x=sells["t"], y=sells["price"], mode="markers", name="venta",
                                 marker=dict(color=T.BAD, size=10, symbol="triangle-down",
                                             line=dict(color="#0f172a", width=1))), row=1, col=1)

    dd = (equity / equity.cummax() - 1.0) * 100
    fig.add_trace(go.Scatter(x=dd.index, y=dd.values, name="drawdown",
                             fill="tozeroy", line=dict(color=T.BAD, width=1),
                             fillcolor="rgba(239,68,68,0.12)"), row=2, col=1)
    fig.update_yaxes(title_text="%", row=2, col=1)
    return _style(fig, height=540)


def normalized_equities(curves: dict[str, pd.Series]) -> go.Figure:
    fig = go.Figure()
    palette = [T.ACCENT, T.ACCENT2, T.GOOD, T.WARN, T.BAD, "#60a5fa", "#f472b6", "#34d399"]
    for i, (name, eq) in enumerate(curves.items()):
        fig.add_trace(go.Scatter(x=eq.index, y=eq.values / eq.iloc[0] * 100, name=name,
                                 line=dict(width=1.8, color=palette[i % len(palette)])))
    return _style(fig, height=380, title="Equity normalizado (base 100)")


def ranking_bars(labels: list[str], values: list[float], title: str) -> go.Figure:
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h",
                           marker=dict(color=T.ACCENT), text=[f"{v:.2f}" for v in values],
                           textposition="auto"))
    return _style(fig, height=max(220, 36 * len(labels)), title=title)


def walkforward_is_oos(folds) -> go.Figure:
    """Barras IS vs OOS por fold: la diferencia visualiza el sobreajuste."""
    idx = [f"F{f.index}" for f in folds]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=idx, y=[f.is_score for f in folds], name="In-sample",
                         marker_color=T.MUTED))
    fig.add_trace(go.Bar(x=idx, y=[f.oos_score for f in folds], name="Out-of-sample",
                         marker_color=T.ACCENT))
    fig.update_layout(barmode="group")
    return _style(fig, height=320, title="In-sample vs Out-of-sample por fold")
