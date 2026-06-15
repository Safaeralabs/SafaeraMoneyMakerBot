"""Sesiones de paper trading en vivo para el dashboard.

Cada bot corre en su propio hilo (LiveSession) y publica su estado en un objeto
compartido que la UI lee periodicamente. Ademas persiste su run, operaciones,
fills y eventos en SQLite, para que el historial sobreviva a reinicios.
LiveManager coordina varios bots.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from safaera.core.types import OrderSide
from safaera.exchange import ExchangeClient, LiveBroker, LiveRunner
from safaera.metrics.performance import evaluate
from safaera.protection import make_wrappers
from safaera.storage import Store
from safaera.strategies import REGISTRY


@dataclass
class LiveState:
    name: str = ""
    status: str = "parado"
    strategy: str = ""
    symbol: str = ""
    timeframe: str = ""
    run_id: int | None = None
    initial_cash: float = 0.0
    last_price: float = 0.0
    equity: float = 0.0
    cash: float = 0.0
    position: float = 0.0
    n_trades: int = 0
    pnl: float = 0.0
    last_action: str = "—"
    times: list = field(default_factory=list)
    equity_curve: list = field(default_factory=list)
    log: list = field(default_factory=list)
    events: list = field(default_factory=list)
    error: str = ""

    @property
    def pnl_pct(self) -> float:
        return (self.pnl / self.initial_cash) if self.initial_cash else 0.0


class LiveSession:
    def __init__(self):
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.state = LiveState()
        self._managers: dict = {}
        self._store: Store | None = None
        self._run_id: int | None = None
        self._broker = None
        self._prev_fills = 0
        self._prev_trades = 0
        self._prev_events = 0

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, *, name, strategy, params, symbol, timeframe, cash, fee, warmup, poll, risk):
        if self.running:
            return
        self._stop.clear()
        self._prev_fills = self._prev_trades = self._prev_events = 0
        self.state = LiveState(name=name, status="conectando", strategy=strategy,
                               symbol=symbol, timeframe=timeframe, initial_cash=cash,
                               equity=cash, cash=cash, last_action="iniciando")
        self._thread = threading.Thread(
            target=self._run, daemon=True,
            kwargs=dict(strategy=strategy, params=params, symbol=symbol, timeframe=timeframe,
                        cash=cash, fee=fee, warmup=warmup, poll=poll, risk=risk))
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self.state.status == "en vivo":
            self.state.status = "deteniendo"

    def _log(self, msg):
        self.state.log.append(msg)
        self.state.log = self.state.log[-50:]

    def _safe(self, fn, *a):
        """Persistir nunca debe tumbar el bucle del bot."""
        try:
            fn(*a)
        except Exception:  # noqa: BLE001
            pass

    def _run(self, *, strategy, params, symbol, timeframe, cash, fee, warmup, poll, risk):
        try:
            client = ExchangeClient("binance", testnet=True, market="spot")
            if not client.authenticated:
                self.state.status, self.state.error = "error", "Sin credenciales testnet (.env)."
                return
            strat = REGISTRY[strategy](**(params or {}))
            broker = LiveBroker(client, symbol, cash=cash, fee_rate=fee)
            wrappers, self._managers = make_wrappers(**risk)
            for wrap in wrappers:
                broker = wrap(broker)
            self._broker = broker
            runner = LiveRunner(strat, broker, client, symbol, timeframe=timeframe, warmup=warmup)

            self._store = Store()
            self._run_id = self._store.create_run(
                kind="paper", strategy=strategy, symbol=symbol, timeframe=timeframe,
                params=params, cash=cash, fee=fee, slippage=0.0, status="en_vivo")
            self.state.run_id = self._run_id

            self.state.status = "en vivo"
            self.state.last_action = "esperando primera vela"
            self._log(f"Conectado. Run #{self._run_id}. Calentando con {warmup} velas...")
            runner.run(poll=poll, on_bar=self._on_bar, should_stop=self._stop.is_set)
            self._finalize("detenido")
            self.state.status = "parado"
            self.state.last_action = "detenido"
            self._log("Sesion detenida.")
        except Exception as exc:  # noqa: BLE001
            self.state.status, self.state.error = "error", str(exc)
            self._finalize("error")
            self._log(f"ERROR: {exc}")

    def _on_bar(self, r, bar):
        s = self.state
        t = datetime.fromtimestamp(bar.timestamp / 1000, tz=timezone.utc)
        s.last_price = bar.close
        s.equity = r.broker.equity
        s.cash = r.broker.cash
        s.position = r.broker.position.qty
        s.n_trades = len(r.broker.trades)
        s.pnl = r.broker.equity - s.initial_cash
        s.times.append(t)
        s.equity_curve.append(r.broker.equity)

        # Fills nuevos -> describir ultima accion y persistir.
        fills = r.broker.fills
        new_fills = fills[self._prev_fills:]
        for f in new_fills:
            if self._run_id:
                self._safe(self._store.append_fill, self._run_id, f)
        if new_fills:
            f = new_fills[-1]
            verb = "COMPRA" if f.side is OrderSide.BUY else "VENTA"
            tag = f" ({f.tag})" if f.tag else ""
            s.last_action = f"{verb} {f.qty:.6f} @ {f.price:.2f}{tag}"
            self._log(f"{t:%H:%M}  {s.last_action}")
        else:
            s.last_action = "en mercado" if s.position else "fuera · esperando señal"
            self._log(f"{t:%H:%M}  close={bar.close:.2f}  eq={s.equity:.2f}  ({s.last_action})")
        self._prev_fills = len(fills)

        # Operaciones cerradas nuevas -> persistir.
        for trade in r.broker.trades[self._prev_trades:]:
            if self._run_id:
                self._safe(self._store.append_trade, self._run_id, trade)
        self._prev_trades = len(r.broker.trades)

        # Eventos de risk/safety nuevos -> persistir y publicar.
        flat = [(lay, e.kind, e.detail) for lay, m in self._managers.items() for e in m.events]
        for lay, kind, detail in flat[self._prev_events:]:
            if self._run_id:
                self._safe(self._store.append_event, self._run_id, lay, kind, detail)
        self._prev_events = len(flat)
        s.events = flat[-25:]

    def _finalize(self, status: str):
        if not (self._store and self._run_id):
            return
        try:
            if len(self.state.equity_curve) > 1 and self._broker is not None:
                eq = pd.Series(self.state.equity_curve, index=pd.to_datetime(self.state.times))
                report = evaluate(eq, self._broker.trades, timeframe=self.state.timeframe)
                self._store.finalize_run(self._run_id, report, status=status)
            else:
                self._store.set_status(self._run_id, status)
        except Exception:  # noqa: BLE001
            self._safe(self._store.set_status, self._run_id, status)


class LiveManager:
    """Coordina varios bots de paper trading concurrentes."""

    def __init__(self):
        self.bots: dict[str, LiveSession] = {}

    def add(self, name: str, **cfg) -> None:
        if name in self.bots and self.bots[name].running:
            return
        sess = LiveSession()
        self.bots[name] = sess
        sess.start(name=name, **cfg)

    def stop(self, name: str) -> None:
        if name in self.bots:
            self.bots[name].stop()

    def remove(self, name: str) -> None:
        if name in self.bots:
            self.bots[name].stop()
            del self.bots[name]

    def any_running(self) -> bool:
        return any(b.running for b in self.bots.values())
