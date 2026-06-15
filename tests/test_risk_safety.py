"""Tests de las capas risk/ y safety/ con datos sinteticos (sin red)."""

from __future__ import annotations

import math

from safaera.core.broker import SimulatedBroker
from safaera.core.engine import BacktestEngine
from safaera.core.strategy import Context, Strategy
from safaera.core.types import Bar
from safaera.risk import RiskManager, fixed_fraction_qty, risk_based_qty, volatility_target_qty
from safaera.safety import SafetyManager


def _bars(prices: list[float], symbol: str = "T/USDT") -> list[Bar]:
    step = 3_600_000
    return [Bar(i * step, p, p, p, p, 1.0, symbol) for i, p in enumerate(prices)]


# --------------------------- sizing ---------------------------
def test_fixed_fraction_qty():
    assert fixed_fraction_qty(10_000, 100, 0.5) == 50.0
    assert fixed_fraction_qty(10_000, 0, 1.0) == 0.0


def test_risk_based_qty():
    # 1% de 10000 = 100$ de riesgo; stop a 5% -> exponer 2000$ -> 20 uds a 100$.
    assert math.isclose(risk_based_qty(10_000, 100, 0.05, 0.01), 20.0)


def test_volatility_target_qty_scales_inverse_to_atr():
    low_vol = volatility_target_qty(10_000, 100, atr=1.0)
    high_vol = volatility_target_qty(10_000, 100, atr=5.0)
    assert high_vol < low_vol  # mas volatilidad -> menos tamano


# --------------------------- RiskManager ---------------------------
class _AlwaysLong(Strategy):
    """Compra todo en la primera barra y nunca vende por si misma."""

    def __init__(self):
        self._in = False

    def on_bar(self, ctx: Context) -> None:
        if not self._in:
            ctx.target_percent(1.0)
            self._in = True


def test_stop_loss_triggers_and_caps_drawdown():
    # Sube y luego se desploma. Con stop-loss al 10% debe salir pronto.
    prices = [100, 110, 120, 100, 80, 60, 40]
    bars = _bars(prices)

    no_stop = BacktestEngine(cash=1000, fee_rate=0, slippage=0).run(_AlwaysLong(), bars)

    captured = {}
    def risk(b):
        m = RiskManager(b, stop_loss=0.10, cooldown=2)
        captured["m"] = m
        return m
    with_stop = BacktestEngine(cash=1000, fee_rate=0, slippage=0).run(
        _AlwaysLong(), bars, wrappers=[risk])

    assert with_stop.final_equity > no_stop.final_equity  # el stop protegio
    kinds = [e.kind for e in captured["m"].events]
    assert "stop_loss" in kinds


def test_take_profit_triggers():
    prices = [100, 105, 130, 131]
    captured = {}
    def risk(b):
        m = RiskManager(b, take_profit=0.10)
        captured["m"] = m
        return m
    BacktestEngine(cash=1000, fee_rate=0, slippage=0).run(_AlwaysLong(), _bars(prices), wrappers=[risk])
    assert any(e.kind == "take_profit" for e in captured["m"].events)


def test_max_exposure_caps_position():
    broker = SimulatedBroker(cash=1000, fee_rate=0, slippage=0, symbol="T/USDT")
    rm = RiskManager(broker, max_exposure=0.5)
    rm.mark(100.0)
    from safaera.core.types import Order, OrderSide
    rm.submit(Order(side=OrderSide.BUY, qty=10.0))  # querria 1000$, tope 500$
    rm.process_pending(Bar(0, 100, 100, 100, 100, 1.0, "T/USDT"))
    assert math.isclose(broker.position.qty, 5.0)  # recortado a 500$/100


# --------------------------- SafetyManager ---------------------------
def test_drawdown_halt_blocks_new_entries():
    broker = SimulatedBroker(cash=1000, fee_rate=0, slippage=0, symbol="T/USDT")
    sm = SafetyManager(broker, max_drawdown=0.10)
    # Simula caida de equity marcando precios sobre una posicion abierta.
    from safaera.core.types import Order, OrderSide
    sm.mark(100.0)
    broker.submit(Order(side=OrderSide.BUY, qty=10.0))
    broker.process_pending(Bar(0, 100, 100, 100, 100, 1.0, "T/USDT"))
    sm.mark(100.0)   # equity ~1000, pico
    sm.mark(80.0)    # equity cae 20% -> debe halt
    assert sm.halted
    # Nueva entrada vetada; un cierre se permite.
    before = len(broker._pending)
    sm.submit(Order(side=OrderSide.BUY, qty=1.0))   # entrada -> vetada
    assert len(broker._pending) == before
    sm.submit(Order(side=OrderSide.SELL, qty=10.0))  # cierre -> permitido
    assert len(broker._pending) == before + 1


def test_kill_switch():
    broker = SimulatedBroker(cash=1000, symbol="T/USDT")
    sm = SafetyManager(broker)
    sm.kill()
    from safaera.core.types import Order, OrderSide
    sm.mark(100.0)
    sm.submit(Order(side=OrderSide.BUY, qty=1.0))
    assert len(broker._pending) == 0  # nada paso


def test_rate_limit():
    broker = SimulatedBroker(cash=10_000, fee_rate=0, slippage=0, symbol="T/USDT")
    sm = SafetyManager(broker, max_orders_per_window=2, window_bars=100)
    from safaera.core.types import Order, OrderSide
    sm.mark(100.0)
    for _ in range(5):
        sm.submit(Order(side=OrderSide.BUY, qty=0.1))
    assert len(broker._pending) == 2  # solo las 2 primeras pasaron
    assert any(e.kind == "rate_limit" for e in sm.events)
