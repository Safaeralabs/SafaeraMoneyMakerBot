"""Carga de configuracion y credenciales.

REGLA DE ORO: las claves API NUNCA se escriben en el codigo ni se commitean.
Se leen de variables de entorno o de un archivo .env (que esta en .gitignore).

Claves esperadas (testnet y real separadas a proposito):
    BINANCE_TESTNET_API_KEY / BINANCE_TESTNET_API_SECRET
    BINANCE_API_KEY         / BINANCE_API_SECRET
"""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(path: str | Path | None = None) -> None:
    """Carga pares CLAVE=valor de un .env a os.environ (sin pisar lo existente).

    Parser minimo, sin dependencias. Ignora comentarios y lineas vacias.
    """
    p = Path(path) if path else _PROJECT_ROOT / ".env"
    if not p.exists():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_credentials(exchange: str = "binance", testnet: bool = True) -> tuple[str | None, str | None]:
    """Devuelve (api_key, api_secret) para el exchange/entorno, o (None, None)."""
    load_dotenv()
    prefix = exchange.upper()
    if testnet:
        key = os.environ.get(f"{prefix}_TESTNET_API_KEY")
        secret = os.environ.get(f"{prefix}_TESTNET_API_SECRET")
    else:
        key = os.environ.get(f"{prefix}_API_KEY")
        secret = os.environ.get(f"{prefix}_API_SECRET")
    return key, secret
