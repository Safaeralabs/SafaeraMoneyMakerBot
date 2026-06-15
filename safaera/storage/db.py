"""Almacen SQLite del framework.

Diseno: conexiones de vida corta por operacion (sqlite es barato de abrir) en
modo WAL, lo que permite que los bots en hilos escriban mientras la UI lee sin
conflictos. Thread-safe sin locks explicitos.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "safaera.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT,
    kind          TEXT,        -- 'backtest' | 'paper'
    status        TEXT,        -- 'completado' | 'en_vivo' | 'detenido'
    strategy      TEXT,
    symbol        TEXT,
    timeframe     TEXT,
    params        TEXT,        -- json
    cash          REAL,
    fee           REAL,
    slippage      REAL,
    since         TEXT,
    until         TEXT,
    total_return  REAL,
    cagr          REAL,
    sharpe        REAL,
    sortino       REAL,
    max_drawdown  REAL,
    volatility    REAL,
    num_trades    INTEGER,
    win_rate      REAL,
    profit_factor REAL,
    final_equity  REAL
);
CREATE TABLE IF NOT EXISTS trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER,
    symbol      TEXT,
    entry_time  INTEGER,
    exit_time   INTEGER,
    qty         REAL,
    entry_price REAL,
    exit_price  REAL,
    pnl         REAL,
    return_pct  REAL
);
CREATE TABLE IF NOT EXISTS fills (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id    INTEGER,
    timestamp INTEGER,
    side      TEXT,
    qty       REAL,
    price     REAL,
    fee       REAL,
    tag       TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    layer  TEXT,
    kind   TEXT,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_trades_run ON trades(run_id);
CREATE INDEX IF NOT EXISTS idx_fills_run ON fills(run_id);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id);
"""


def _clean(x):
    """inf/-inf no son representables limpiamente: se guardan como NULL."""
    if x is None:
        return None
    if x != x or x in (float("inf"), float("-inf")):
        return None
    return x


class Store:
    def __init__(self, path: str | Path | None = None):
        self.path = str(path or DEFAULT_DB)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as c:
            c.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    # ------------------------------------------------------------------ #
    # Escritura
    # ------------------------------------------------------------------ #
    def create_run(self, *, kind, strategy, symbol, timeframe, params, cash, fee,
                   slippage, since=None, until=None, status="en_vivo") -> int:
        with self._connect() as c:
            cur = c.execute(
                """INSERT INTO runs(created_at, kind, status, strategy, symbol, timeframe,
                       params, cash, fee, slippage, since, until)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (time.strftime("%Y-%m-%d %H:%M:%S"), kind, status, strategy, symbol,
                 timeframe, json.dumps(params or {}), cash, fee, slippage,
                 str(since) if since else None, str(until) if until else None),
            )
            return int(cur.lastrowid)

    def finalize_run(self, run_id: int, report, status: str = "completado") -> None:
        with self._connect() as c:
            c.execute(
                """UPDATE runs SET status=?, total_return=?, cagr=?, sharpe=?, sortino=?,
                       max_drawdown=?, volatility=?, num_trades=?, win_rate=?,
                       profit_factor=?, final_equity=? WHERE id=?""",
                (status, _clean(report.total_return), _clean(report.cagr),
                 _clean(report.sharpe), _clean(report.sortino), _clean(report.max_drawdown),
                 _clean(report.volatility), report.num_trades, _clean(report.win_rate),
                 _clean(report.profit_factor), _clean(report.final_equity), run_id),
            )

    def set_status(self, run_id: int, status: str) -> None:
        with self._connect() as c:
            c.execute("UPDATE runs SET status=? WHERE id=?", (status, run_id))

    def append_trade(self, run_id: int, t) -> None:
        with self._connect() as c:
            c.execute(
                """INSERT INTO trades(run_id, symbol, entry_time, exit_time, qty,
                       entry_price, exit_price, pnl, return_pct) VALUES(?,?,?,?,?,?,?,?,?)""",
                (run_id, t.symbol, t.entry_time, t.exit_time, t.qty, t.entry_price,
                 t.exit_price, t.pnl, t.return_pct),
            )

    def append_fill(self, run_id: int, f) -> None:
        with self._connect() as c:
            c.execute(
                "INSERT INTO fills(run_id, timestamp, side, qty, price, fee, tag) VALUES(?,?,?,?,?,?,?)",
                (run_id, f.timestamp, getattr(f.side, "value", str(f.side)), f.qty, f.price, f.fee, f.tag),
            )

    def append_event(self, run_id: int, layer: str, kind: str, detail: str) -> None:
        with self._connect() as c:
            c.execute("INSERT INTO events(run_id, layer, kind, detail) VALUES(?,?,?,?)",
                      (run_id, layer, kind, detail))

    def save_backtest(self, *, strategy, symbol, timeframe, params, cash, fee, slippage,
                      report, trades, fills, events=None, since=None, until=None) -> int:
        """Atajo: crea el run, vuelca todo y lo finaliza. Devuelve run_id."""
        run_id = self.create_run(kind="backtest", strategy=strategy, symbol=symbol,
                                  timeframe=timeframe, params=params, cash=cash, fee=fee,
                                  slippage=slippage, since=since, until=until,
                                  status="completado")
        with self._connect() as c:
            c.executemany(
                """INSERT INTO trades(run_id, symbol, entry_time, exit_time, qty,
                       entry_price, exit_price, pnl, return_pct) VALUES(?,?,?,?,?,?,?,?,?)""",
                [(run_id, t.symbol, t.entry_time, t.exit_time, t.qty, t.entry_price,
                  t.exit_price, t.pnl, t.return_pct) for t in trades],
            )
            c.executemany(
                "INSERT INTO fills(run_id, timestamp, side, qty, price, fee, tag) VALUES(?,?,?,?,?,?,?)",
                [(run_id, f.timestamp, getattr(f.side, "value", str(f.side)), f.qty,
                  f.price, f.fee, f.tag) for f in fills],
            )
            if events:
                c.executemany("INSERT INTO events(run_id, layer, kind, detail) VALUES(?,?,?,?)",
                              [(run_id, lay, k, d) for lay, k, d in events])
        self.finalize_run(run_id, report)
        return run_id

    # ------------------------------------------------------------------ #
    # Lectura
    # ------------------------------------------------------------------ #
    def list_runs(self, limit: int = 200) -> list[dict]:
        with self._connect() as c:
            rows = c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_run(self, run_id: int) -> dict | None:
        with self._connect() as c:
            r = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        return dict(r) if r else None

    def get_trades(self, run_id: int) -> list[dict]:
        with self._connect() as c:
            rows = c.execute("SELECT * FROM trades WHERE run_id=? ORDER BY exit_time", (run_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_events(self, run_id: int) -> list[dict]:
        with self._connect() as c:
            rows = c.execute("SELECT * FROM events WHERE run_id=?", (run_id,)).fetchall()
        return [dict(r) for r in rows]

    def delete_run(self, run_id: int) -> None:
        with self._connect() as c:
            for tbl in ("trades", "fills", "events"):
                c.execute(f"DELETE FROM {tbl} WHERE run_id=?", (run_id,))
            c.execute("DELETE FROM runs WHERE id=?", (run_id,))
