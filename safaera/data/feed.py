"""Descarga y cacheo de datos OHLCV de exchanges de cripto via ccxt.

Los datos se cachean en parquet bajo data/cache/ para no re-descargar.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from safaera.core.types import Bar

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"


def _cache_path(exchange: str, symbol: str, timeframe: str) -> Path:
    safe = symbol.replace("/", "-").replace(":", "_")
    return CACHE_DIR / f"{exchange}_{safe}_{timeframe}.parquet"


def _timeframe_ms(timeframe: str) -> int:
    unit = timeframe[-1]
    n = int(timeframe[:-1])
    mult = {"m": 60_000, "h": 3_600_000, "d": 86_400_000, "w": 604_800_000}
    return n * mult[unit]


def load_ohlcv(
    symbol: str = "BTC/USDT",
    timeframe: str = "1h",
    since: str | None = None,
    until: str | None = None,
    exchange: str = "binance",
    limit_per_call: int = 1000,
    use_cache: bool = True,
) -> pd.DataFrame:
    """Devuelve un DataFrame OHLCV indexado por datetime UTC.

    since/until en formato 'YYYY-MM-DD' (UTC). Si since es None, descarga lo
    que el exchange devuelva por defecto.
    """
    cache = _cache_path(exchange, symbol, timeframe)
    if use_cache and cache.exists():
        df = pd.read_parquet(cache)
        if _covers(df, since, until, timeframe):
            return _slice(df, since, until)

    df = _download(symbol, timeframe, since, until, exchange, limit_per_call)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if use_cache:
        merged = df
        if cache.exists():
            old = pd.read_parquet(cache)
            merged = pd.concat([old, df])
            merged = merged[~merged.index.duplicated(keep="last")].sort_index()
        merged.to_parquet(cache)
    return _slice(df, since, until)


def _download(
    symbol: str,
    timeframe: str,
    since: str | None,
    until: str | None,
    exchange: str,
    limit_per_call: int,
) -> pd.DataFrame:
    import ccxt

    ex = getattr(ccxt, exchange)({"enableRateLimit": True})
    tf_ms = _timeframe_ms(timeframe)
    since_ms = _to_ms(since) if since else None
    until_ms = _to_ms(until) if until else int(time.time() * 1000)

    rows: list[list[float]] = []
    cursor = since_ms
    while True:
        batch = ex.fetch_ohlcv(symbol, timeframe, since=cursor, limit=limit_per_call)
        if not batch:
            break
        rows.extend(batch)
        last_ts = batch[-1][0]
        cursor = last_ts + tf_ms
        if cursor >= until_ms or len(batch) < limit_per_call:
            break

    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df = df.drop_duplicates(subset="timestamp")
    df["dt"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df.set_index("dt").sort_index()


def _to_ms(date_str: str) -> int:
    return int(pd.Timestamp(date_str, tz="UTC").timestamp() * 1000)


def _covers(df: pd.DataFrame, since: str | None, until: str | None, timeframe: str) -> bool:
    """¿La cache cubre TODO el rango pedido, sin huecos internos?

    No basta con comprobar los extremos: una cache con un agujero en medio
    (p.ej. por descargas de rangos disjuntos) daria datos incompletos en
    silencio. Verificamos tambien que dentro de [since, until] no haya saltos
    mayores a ~1.5x el timeframe.
    """
    if df.empty:
        return False
    window = _slice(df, since, until)
    if len(window) < 2:
        return False

    tolerated = pd.Timedelta(milliseconds=_timeframe_ms(timeframe) * 1.5)
    # Los extremos se comprueban sobre la VENTANA recortada (no sobre toda la
    # cache): asi detectamos que los datos se truncan antes de `until` aunque
    # la cache tenga barras posteriores de otro rango disjunto.
    if since and window.index.min() > pd.Timestamp(since, tz="UTC") + tolerated:
        return False
    if until and window.index.max() < pd.Timestamp(until, tz="UTC") - tolerated:
        return False
    # Sin huecos internos.
    max_gap = window.index.to_series().diff().dropna().max()
    return max_gap <= tolerated


def _slice(df: pd.DataFrame, since: str | None, until: str | None) -> pd.DataFrame:
    out = df
    if since:
        out = out[out.index >= pd.Timestamp(since, tz="UTC")]
    if until:
        out = out[out.index <= pd.Timestamp(until, tz="UTC")]
    return out


def bars_from_df(df: pd.DataFrame, symbol: str) -> list[Bar]:
    """Convierte un DataFrame OHLCV en una lista de Bar para el motor."""
    return [
        Bar(
            timestamp=int(row.timestamp),
            open=float(row.open),
            high=float(row.high),
            low=float(row.low),
            close=float(row.close),
            volume=float(row.volume),
            symbol=symbol,
        )
        for row in df.itertuples()
    ]
