"""Tests de la capa de datos (sin red): deteccion de cobertura de cache."""

from __future__ import annotations

import pandas as pd

from safaera.data.feed import _covers


def _df(start: str, periods: int, freq: str = "1D") -> pd.DataFrame:
    idx = pd.date_range(start, periods=periods, freq=freq, tz="UTC")
    return pd.DataFrame({"close": range(periods)}, index=idx)


def test_covers_contiguous_range():
    df = _df("2022-01-01", 365)
    assert _covers(df, "2022-02-01", "2022-06-01", "1d") is True


def test_covers_detects_truncation_before_until():
    # La cache tiene un tramo hasta sept-2022 y luego salta a 2023 (rango disjunto).
    part1 = _df("2022-01-01", 269)              # -> ~2022-09-26
    part2 = _df("2023-01-01", 100)
    df = pd.concat([part1, part2])
    # Pedimos todo 2022: los datos se truncan en sept -> NO cubre.
    assert _covers(df, "2022-01-01", "2022-12-31", "1d") is False


def test_covers_detects_internal_gap():
    part1 = _df("2022-01-01", 60)
    part2 = _df("2022-06-01", 60)  # hueco de varios meses en medio
    df = pd.concat([part1, part2])
    assert _covers(df, "2022-01-01", "2022-07-01", "1d") is False


def test_covers_missing_start():
    df = _df("2022-03-01", 100)
    assert _covers(df, "2022-01-01", "2022-04-01", "1d") is False
