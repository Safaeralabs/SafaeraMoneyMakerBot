"""Libreria de indicadores tecnicos reutilizables.

Funciones puras sobre pandas.Series/DataFrame. Devuelven series alineadas al
indice de entrada (con NaN en el periodo de calentamiento). Las estrategias
toman el ultimo valor; el motor garantiza que no hay lookahead porque solo se
les pasa el historico hasta la barra actual.
"""

from __future__ import annotations

import pandas as pd


def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period).mean()


def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def roc(series: pd.Series, period: int) -> pd.Series:
    """Rate of change: retorno porcentual respecto a hace `period` barras."""
    return series.pct_change(period)


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """RSI con suavizado de Wilder. Devuelve valores en [0, 100]."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    out = 100.0 - 100.0 / (1.0 + rs)
    # Si no hubo perdidas, RSI = 100; si no hubo ganancias, RSI = 0.
    out = out.where(avg_loss != 0, 100.0)
    out = out.where(avg_gain != 0, 0.0)
    return out


def bollinger(
    series: pd.Series, period: int = 20, num_std: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bandas de Bollinger. Devuelve (media, banda_superior, banda_inferior)."""
    mid = series.rolling(period).mean()
    std = series.rolling(period).std(ddof=0)
    upper = mid + num_std * std
    lower = mid - num_std * std
    return mid, upper, lower


def macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD. Devuelve (linea_macd, linea_senal, histograma)."""
    macd_line = ema(series, fast) - ema(series, slow)
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def donchian(
    high: pd.Series, low: pd.Series, period: int = 20
) -> tuple[pd.Series, pd.Series]:
    """Canal de Donchian. Devuelve (maximo, minimo) de las ultimas `period`
    barras EXCLUYENDO la barra actual (para que romper el canal sea una senal
    valida y no trivialmente cierta)."""
    upper = high.shift(1).rolling(period).max()
    lower = low.shift(1).rolling(period).min()
    return upper, lower


def atr(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
) -> pd.Series:
    """Average True Range: medida de volatilidad (util para sizing y stops)."""
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
