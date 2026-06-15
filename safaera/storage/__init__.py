"""Persistencia en SQLite: runs, operaciones, fills y eventos.

Un solo archivo (data/safaera.db), sin servidor. Guarda el historial de
backtests y sesiones de paper para que nada se pierda al reiniciar.
"""

from safaera.storage.db import Store, DEFAULT_DB

__all__ = ["Store", "DEFAULT_DB"]
