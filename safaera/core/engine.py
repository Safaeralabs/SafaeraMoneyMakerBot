"""Motor de backtest event-driven (barra a barra).

Orden de cada barra:
  1. Se ejecutan las ordenes pendientes a la APERTURA (evita lookahead).
  2. Se marca el equity al CIERRE.
  3. La estrategia ve la barra y puede emitir ordenes (->barra siguiente).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from safaera.core.broker import SimulatedBroker, Trade
from safaera.core.strategy import Context, Strategy
from safaera.core.types import Bar, Fill


@dataclass
class BacktestResult:
    equity_curve: pd.Series  # indexado por datetime UTC
    trades: list[Trade]
    initial_cash: float
    final_equity: float
    fill_log: list[Fill]

    @property
    def fills(self) -> int:
        return len(self.fill_log)

    @property
    def price_curve(self) -> pd.Series | None:
        return getattr(self, "_price_curve", None)


class BacktestEngine:
    def __init__(
        self,
        cash: float = 10_000.0,
        fee_rate: float = 0.001,
        slippage: float = 0.0005,
    ):
        self.cash = cash
        self.fee_rate = fee_rate
        self.slippage = slippage

    def run(self, strategy: Strategy, bars: list[Bar], wrappers=None) -> BacktestResult:
        """wrappers: lista de callables broker->broker (RiskManager, SafetyManager...)
        que envuelven el broker simulado en orden (el primero queda mas interno)."""
        if not bars:
            raise ValueError("No hay barras para backtestear.")

        symbol = bars[0].symbol
        broker = SimulatedBroker(
            cash=self.cash,
            fee_rate=self.fee_rate,
            slippage=self.slippage,
            symbol=symbol,
        )
        for wrap in wrappers or []:
            broker = wrap(broker)
        ctx = Context(broker, symbol)

        broker.mark(bars[0].open)
        strategy.on_start(ctx)

        timestamps: list[int] = []
        equity: list[float] = []
        prices: list[float] = []

        for bar in bars:
            broker.process_pending(bar)  # fill a la apertura
            broker.mark(bar.close)       # valoracion al cierre
            ctx._push_bar(bar)
            strategy.on_bar(ctx)

            timestamps.append(bar.timestamp)
            equity.append(broker.equity)
            prices.append(bar.close)

        strategy.on_finish(ctx)

        idx = pd.to_datetime(timestamps, unit="ms", utc=True)
        result = BacktestResult(
            equity_curve=pd.Series(equity, index=idx, name="equity"),
            trades=broker.trades,
            initial_cash=self.cash,
            final_equity=broker.equity,
            fill_log=broker.fills,
        )
        result._price_curve = pd.Series(prices, index=idx, name="price")
        return result
