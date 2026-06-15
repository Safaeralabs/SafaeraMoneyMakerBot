"""Tests de la libreria de indicadores."""

from __future__ import annotations

import numpy as np
import pandas as pd

from safaera.indicators import atr, bollinger, donchian, ema, macd, roc, rsi, sma


def test_sma_ema_basic():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    assert sma(s, 2).iloc[-1] == 4.5
    assert not np.isnan(ema(s, 2).iloc[-1])


def test_rsi_all_gains_is_100():
    s = pd.Series(np.arange(1, 50, dtype=float))  # estrictamente creciente
    assert rsi(s, 14).iloc[-1] == 100.0


def test_rsi_all_losses_is_0():
    s = pd.Series(np.arange(50, 1, -1, dtype=float))  # estrictamente decreciente
    assert rsi(s, 14).iloc[-1] == 0.0


def test_rsi_bounded():
    rng = np.random.default_rng(42)
    s = pd.Series(100 + np.cumsum(rng.normal(0, 1, 200)))
    r = rsi(s, 14).dropna()
    assert (r >= 0).all() and (r <= 100).all()


def test_bollinger_ordering():
    rng = np.random.default_rng(0)
    s = pd.Series(100 + np.cumsum(rng.normal(0, 1, 100)))
    mid, up, low = bollinger(s, 20, 2.0)
    valid = mid.dropna().index
    assert (up.loc[valid] >= mid.loc[valid]).all()
    assert (low.loc[valid] <= mid.loc[valid]).all()


def test_macd_hist_is_line_minus_signal():
    rng = np.random.default_rng(1)
    s = pd.Series(100 + np.cumsum(rng.normal(0, 1, 200)))
    line, sig, hist = macd(s)
    assert np.allclose((line - sig).values, hist.values, equal_nan=True)


def test_donchian_excludes_current_bar():
    high = pd.Series([1.0, 2.0, 3.0, 10.0])
    low = pd.Series([1.0, 1.0, 1.0, 1.0])
    upper, lower = donchian(high, low, 2)
    # En el indice 3, el maximo de las 2 barras previas (idx 1,2) es 3, no 10.
    assert upper.iloc[3] == 3.0


def test_roc_and_atr_run():
    rng = np.random.default_rng(2)
    close = pd.Series(100 + np.cumsum(rng.normal(0, 1, 100)))
    high = close + 1
    low = close - 1
    assert not roc(close, 10).dropna().empty
    assert (atr(high, low, close, 14).dropna() >= 0).all()
