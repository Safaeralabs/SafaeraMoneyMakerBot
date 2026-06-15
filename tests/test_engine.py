"""Tests del motor y el broker con datos sinteticos (sin red)."""

from __future__ import annotations

import math

from safaera.core.engine import BacktestEngine
from safaera.core.strategy import Context, Strategy
from safaera.core.types import Bar
from safaera.metrics.performance import evaluate
from safaera.strategies import BuyAndHold


def _ramp_bars(prices: list[float], symbol: str = "TEST/USDT", step_ms: int = 3_600_000) -> list[Bar]:
    bars = []
    for i, p in enumerate(prices):
        bars.append(
            Bar(timestamp=i * step_ms, open=p, high=p, low=p, close=p, volume=1.0, symbol=symbol)
        )
    return bars


def test_buy_and_hold_tracks_price():
    # Precio que se duplica: el equity (sin costes) debe casi duplicarse.
    prices = [100.0, 110.0, 120.0, 150.0, 200.0]
    bars = _ramp_bars(prices)
    engine = BacktestEngine(cash=1000.0, fee_rate=0.0, slippage=0.0)
    result = engine.run(BuyAndHold(), bars)
    # Entra en la 2a barra a precio 110 (apertura siguiente a la senal).
    # 1000/110 ~ 9.09 unidades * 200 final ~ 1818.
    assert result.final_equity > 1700.0
    assert result.equity_curve.iloc[0] == 1000.0


def test_no_lookahead_fill_at_next_open():
    # Una estrategia que compra en la 1a barra se llena en la APERTURA de la 2a.
    class BuyOnce(Strategy):
        def __init__(self):
            self.done = False

        def on_bar(self, ctx: Context) -> None:
            if not self.done:
                ctx.buy(1.0)
                self.done = True

    bars = _ramp_bars([100.0, 200.0, 300.0])
    engine = BacktestEngine(cash=1000.0, fee_rate=0.0, slippage=0.0)
    result = engine.run(BuyOnce(), bars)
    # Compra 1 unidad a 200 (apertura barra 2). Cash 800 + 1*300 = 1100.
    assert math.isclose(result.final_equity, 1100.0, rel_tol=1e-9)


def test_fees_reduce_equity():
    bars = _ramp_bars([100.0, 100.0, 100.0])
    no_fee = BacktestEngine(cash=1000.0, fee_rate=0.0, slippage=0.0).run(BuyAndHold(), bars)
    with_fee = BacktestEngine(cash=1000.0, fee_rate=0.01, slippage=0.0).run(BuyAndHold(), bars)
    assert with_fee.final_equity < no_fee.final_equity


def test_metrics_basic():
    prices = [100.0 * (1.01 ** i) for i in range(200)]
    bars = _ramp_bars(prices)
    result = BacktestEngine(cash=1000.0, fee_rate=0.0, slippage=0.0).run(BuyAndHold(), bars)
    report = evaluate(result.equity_curve, result.trades, timeframe="1h")
    assert report.total_return > 0
    assert report.max_drawdown <= 0
