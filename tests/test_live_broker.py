"""Tests del LiveBroker con un cliente de exchange falso (sin red)."""

from __future__ import annotations

import math

from safaera.core.types import Order, OrderSide, OrderType
from safaera.exchange.live_broker import LiveBroker


class FakeClient:
    """Simula create_market_order devolviendo un fill al precio configurado."""

    def __init__(self, price: float):
        self.price = price
        self.orders: list[tuple[str, str, float]] = []

    def create_market_order(self, symbol: str, side: str, qty: float) -> dict:
        self.orders.append((symbol, side, qty))
        return {"average": self.price, "filled": qty, "timestamp": 1_700_000_000_000}


def _mkt(side: OrderSide, qty: float) -> Order:
    return Order(side=side, qty=qty, type=OrderType.MARKET)


def test_buy_routes_order_and_updates_account():
    client = FakeClient(price=100.0)
    broker = LiveBroker(client, "BTC/USDT", cash=1000.0, fee_rate=0.0)
    broker.mark(100.0)

    broker.submit(_mkt(OrderSide.BUY, 2.0))
    assert len(client.orders) == 0  # encolada, aun no enviada
    broker.process_pending()

    assert client.orders == [("BTC/USDT", "buy", 2.0)]
    assert math.isclose(broker.cash, 800.0)        # 1000 - 2*100
    assert math.isclose(broker.position.qty, 2.0)
    assert math.isclose(broker.equity, 1000.0)     # 800 cash + 2*100


def test_fee_is_deducted():
    client = FakeClient(price=100.0)
    broker = LiveBroker(client, "BTC/USDT", cash=1000.0, fee_rate=0.01)
    broker.submit(_mkt(OrderSide.BUY, 1.0))
    broker.process_pending()
    # 1000 - 1*100 - (100*1*0.01) = 899
    assert math.isclose(broker.cash, 899.0)


def test_round_trip_records_trade():
    client = FakeClient(price=100.0)
    broker = LiveBroker(client, "BTC/USDT", cash=1000.0, fee_rate=0.0)
    broker.submit(_mkt(OrderSide.BUY, 1.0))
    broker.process_pending()

    client.price = 150.0  # el precio sube
    broker.submit(_mkt(OrderSide.SELL, 1.0))
    broker.process_pending()

    assert len(broker.trades) == 1
    t = broker.trades[0]
    assert math.isclose(t.pnl, 50.0)        # (150-100)*1
    assert math.isclose(broker.cash, 1050.0)


def test_interface_matches_simulated_broker():
    # El runner y el Context dependen de este interfaz comun.
    from safaera.core.broker import SimulatedBroker

    for attr in ("cash", "position", "equity", "trades", "submit", "process_pending", "mark"):
        assert hasattr(LiveBroker(FakeClient(1.0), "BTC/USDT"), attr)
        assert hasattr(SimulatedBroker(), attr)
