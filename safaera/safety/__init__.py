"""Capa de SEGURIDAD: el ultimo veto antes del broker.

A diferencia de risk (que dimensiona y protege cada posicion), safety vigila el
sistema entero y puede frenarlo: halt por drawdown, limite de ordenes, kill
switch manual y verificaciones de cordura. Nunca bloquea un CIERRE (reducir
exposicion siempre debe poder ejecutarse).
"""

from safaera.safety.manager import SafetyEvent, SafetyManager

__all__ = ["SafetyManager", "SafetyEvent"]
