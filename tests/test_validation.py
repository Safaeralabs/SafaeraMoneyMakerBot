"""Tests del modulo de validacion con datos sinteticos (sin red)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from safaera.validation import expand_grid, optimize, train_test_split, walk_forward


def _trending_df(n: int = 600, seed: int = 0) -> pd.DataFrame:
    """Serie con tendencia alcista + ruido, OHLCV plausible."""
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.001, 0.02, n)
    close = 100 * np.exp(np.cumsum(rets))
    idx = pd.date_range("2020-01-01", periods=n, freq="1D", tz="UTC")
    return pd.DataFrame(
        {
            "timestamp": (idx.view("int64") // 1_000_000),
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 1.0,
        },
        index=idx,
    )


def test_expand_grid():
    assert expand_grid({}) == [{}]
    combos = expand_grid({"a": [1, 2], "b": [3]})
    assert {"a": 1, "b": 3} in combos and {"a": 2, "b": 3} in combos
    assert len(combos) == 2


def test_train_test_split_is_chronological():
    df = _trending_df(100)
    train, test = train_test_split(df, 0.7)
    assert len(train) == 70 and len(test) == 30
    assert train.index.max() < test.index.min()


def test_optimize_returns_best_and_table():
    df = _trending_df(400)
    res = optimize("sma_crossover", df, "TEST/USDT",
                   {"fast": [10, 20], "slow": [50, 100]}, metric="sharpe")
    assert set(res.best_params) == {"fast", "slow"}
    assert "sharpe" in res.table.columns
    # La mejor fila debe tener el score maximo de la tabla.
    assert res.best_score == res.table["sharpe"].max()


def test_optimize_handles_invalid_combos():
    # fast >= slow lanza ValueError en la estrategia -> debe puntuar -inf, no romper.
    df = _trending_df(300)
    res = optimize("sma_crossover", df, "TEST/USDT",
                   {"fast": [50], "slow": [20]}, metric="sharpe")
    assert res.best_score == float("-inf")


def test_walk_forward_runs_and_reports_oos():
    df = _trending_df(600)
    wf = walk_forward("sma_crossover", df, "TEST/USDT",
                      {"fast": [10, 20], "slow": [50, 100]},
                      metric="sharpe", n_folds=3, initial_train=0.5)
    assert len(wf.folds) == 3
    assert len(wf.oos_equity) > 0
    # Cada fold testea despues de entrenar.
    for f in wf.folds:
        assert f.train_end <= f.test_start
    # degradation = is_avg - oos_avg
    assert np.isclose(wf.degradation, wf.is_avg - wf.oos_avg)
