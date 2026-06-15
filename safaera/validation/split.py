"""Division temporal de datos. NUNCA aleatoria: el orden importa en series
temporales (no puedes entrenar con el futuro y testear con el pasado)."""

from __future__ import annotations

import pandas as pd


def train_test_split(df: pd.DataFrame, train_ratio: float = 0.7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parte cronologica: primer `train_ratio` para entrenar, resto para test.

    El conjunto de test es estrictamente posterior al de entrenamiento.
    """
    if not 0.0 < train_ratio < 1.0:
        raise ValueError("train_ratio debe estar en (0, 1)")
    cut = int(len(df) * train_ratio)
    return df.iloc[:cut], df.iloc[cut:]
