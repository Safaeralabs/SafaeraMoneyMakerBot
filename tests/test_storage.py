"""Tests de la capa de persistencia SQLite (base de datos temporal)."""

from __future__ import annotations

from safaera.core.account import Trade
from safaera.core.types import Fill, OrderSide
from safaera.metrics.performance import PerformanceReport
from safaera.storage import Store


def _report(**kw) -> PerformanceReport:
    base = dict(total_return=0.5, cagr=0.3, sharpe=1.2, sortino=1.5, max_drawdown=-0.2,
                volatility=0.4, num_trades=3, win_rate=0.66, profit_factor=2.1,
                avg_win=100.0, avg_loss=-50.0, exposure=0.8, final_equity=15000.0)
    base.update(kw)
    return PerformanceReport(**base)


def _trade() -> Trade:
    return Trade(symbol="BTC/USDT", entry_time=1000, exit_time=2000, qty=1.0,
                 entry_price=100.0, exit_price=150.0, pnl=50.0, return_pct=0.5)


def _fill() -> Fill:
    return Fill(timestamp=1000, side=OrderSide.BUY, qty=1.0, price=100.0, fee=0.1, tag="entry")


def test_save_and_read_backtest(tmp_path):
    store = Store(tmp_path / "t.db")
    run_id = store.save_backtest(
        strategy="sma_crossover", symbol="BTC/USDT", timeframe="1d", params={"fast": 10, "slow": 50},
        cash=10000, fee=0.001, slippage=0.0005, report=_report(),
        trades=[_trade()], fills=[_fill()], events=[("risk", "stop_loss", "−5%")],
        since="2022-01-01", until="2022-12-31")
    assert run_id == 1

    run = store.get_run(run_id)
    assert run["strategy"] == "sma_crossover"
    assert run["sharpe"] == 1.2
    assert run["status"] == "completado"

    trades = store.get_trades(run_id)
    assert len(trades) == 1 and trades[0]["pnl"] == 50.0
    assert len(store.get_events(run_id)) == 1


def test_inf_profit_factor_stored_as_null(tmp_path):
    store = Store(tmp_path / "t.db")
    rid = store.save_backtest(strategy="rsi", symbol="BTC/USDT", timeframe="1d", params={},
                              cash=10000, fee=0.0, slippage=0.0,
                              report=_report(profit_factor=float("inf")),
                              trades=[], fills=[])
    assert store.get_run(rid)["profit_factor"] is None


def test_list_and_delete(tmp_path):
    store = Store(tmp_path / "t.db")
    for _ in range(3):
        store.save_backtest(strategy="macd", symbol="ETH/USDT", timeframe="1h", params={},
                            cash=1000, fee=0, slippage=0, report=_report(), trades=[], fills=[])
    runs = store.list_runs()
    assert len(runs) == 3
    assert runs[0]["id"] > runs[-1]["id"]  # mas reciente primero

    store.delete_run(runs[0]["id"])
    assert len(store.list_runs()) == 2


def test_live_run_lifecycle(tmp_path):
    store = Store(tmp_path / "t.db")
    rid = store.create_run(kind="paper", strategy="bollinger", symbol="BTC/USDT",
                           timeframe="1m", params={}, cash=1000, fee=0.001, slippage=0)
    assert store.get_run(rid)["status"] == "en_vivo"
    store.append_fill(rid, _fill())
    store.append_trade(rid, _trade())
    store.finalize_run(rid, _report(), status="detenido")
    run = store.get_run(rid)
    assert run["status"] == "detenido" and run["num_trades"] == 3
    assert len(store.get_trades(rid)) == 1
