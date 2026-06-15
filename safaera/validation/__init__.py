"""Validacion de estrategias: la defensa contra el sobreajuste.

Un backtest sobre un unico periodo, con parametros elegidos a posteriori, casi
siempre miente. Este modulo automatiza la validacion honesta:
  - train/test split: optimizar en una parte, juzgar en otra nunca vista.
  - optimize: busqueda en rejilla de parametros.
  - walk_forward: re-optimizar en ventanas que avanzan, evaluar siempre fuera
    de muestra. La degradacion IS->OOS mide cuanto te estas enganando.
"""

from safaera.validation.split import train_test_split
from safaera.validation.optimize import OptimizeResult, expand_grid, optimize
from safaera.validation.walkforward import FoldResult, WalkForwardResult, walk_forward
from safaera.validation.grids import PARAM_GRIDS

__all__ = [
    "train_test_split",
    "optimize",
    "OptimizeResult",
    "expand_grid",
    "walk_forward",
    "WalkForwardResult",
    "FoldResult",
    "PARAM_GRIDS",
]
