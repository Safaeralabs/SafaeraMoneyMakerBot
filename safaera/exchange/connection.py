"""Cliente de exchange (Binance via ccxt), con soporte de testnet (sandbox).

Por defecto apunta a TESTNET: dinero falso, misma API. Operar contra la cuenta
real exige pasar testnet=False de forma explicita.
"""

from __future__ import annotations

from safaera.config import get_credentials


class ExchangeClient:
    def __init__(
        self,
        exchange: str = "binance",
        testnet: bool = True,
        market: str = "spot",
    ):
        import ccxt

        self.exchange_name = exchange
        self.testnet = testnet
        self.market = market

        key, secret = get_credentials(exchange, testnet)
        self._authed = bool(key and secret)

        options: dict = {"enableRateLimit": True, "options": {"defaultType": market}}
        if self._authed:
            options["apiKey"] = key
            options["secret"] = secret

        self._client = getattr(ccxt, exchange)(options)
        if testnet:
            # Cambia los endpoints a los de prueba (testnet.binance.vision).
            self._client.set_sandbox_mode(True)

    @property
    def authenticated(self) -> bool:
        return self._authed

    # --- endpoints publicos (no requieren claves) ---
    def ping(self) -> bool:
        """Carga los mercados: confirma conectividad y credenciales validas."""
        self._client.load_markets()
        return True

    def server_time(self) -> int:
        return self._client.fetch_time()

    def price(self, symbol: str) -> float:
        return float(self._client.fetch_ticker(symbol)["last"])

    # --- endpoints privados (requieren claves) ---
    def balances(self, nonzero: bool = True) -> dict[str, float]:
        if not self._authed:
            raise RuntimeError(
                "Sin credenciales. Define las claves en .env o variables de entorno "
                "(ver .env.example) para leer el balance."
            )
        total = self._client.fetch_balance()["total"]
        if nonzero:
            return {k: v for k, v in total.items() if v}
        return total

    def fetch_ohlcv(self, symbol: str, timeframe: str = "1m", limit: int = 200) -> list[list[float]]:
        """Ultimas `limit` velas [ts, o, h, l, c, v]. La ultima puede estar en curso."""
        return self._client.fetch_ohlcv(symbol, timeframe, limit=limit)

    def amount_to_precision(self, symbol: str, qty: float) -> float:
        """Redondea la cantidad a la precision/lote que exige el mercado."""
        self._client.load_markets()
        return float(self._client.amount_to_precision(symbol, qty))

    def min_amount(self, symbol: str) -> float:
        self._client.load_markets()
        return float(self._client.markets[symbol]["limits"]["amount"].get("min") or 0.0)

    def create_market_order(self, symbol: str, side: str, qty: float) -> dict:
        """Lanza una orden de mercado. side en {'buy','sell'}. qty en moneda base.

        Redondea a la precision del mercado. Devuelve el dict unificado de ccxt.
        """
        if not self._authed:
            raise RuntimeError("Sin credenciales: no se pueden enviar ordenes.")
        amount = self.amount_to_precision(symbol, qty)
        if amount <= 0:
            raise ValueError(f"Cantidad {qty} redondea a 0 para {symbol}.")
        return self._client.create_order(symbol, "market", side, amount)

    def all_tickers(self) -> dict:
        """Precios de todos los mercados en una sola llamada."""
        return self._client.fetch_tickers()

    def portfolio(self, quote: str = "USDT") -> tuple[dict, float]:
        """Cartera completa valorada en `quote`.

        Devuelve ({asset: {amount, price, value}}, valor_total). Los activos sin
        mercado contra `quote` quedan con valor 0 (no se pueden valorar).
        """
        if not self._authed:
            raise RuntimeError("Sin credenciales: no se puede leer la cartera.")
        bals = self.balances(nonzero=True)
        try:
            tickers = self.all_tickers()
        except Exception:  # noqa: BLE001
            tickers = {}
        rows: dict = {}
        total = 0.0
        for asset, amount in bals.items():
            if asset == quote:
                price, value = 1.0, float(amount)
            else:
                t = tickers.get(f"{asset}/{quote}")
                price = float(t["last"]) if t and t.get("last") else 0.0
                value = price * float(amount)
            rows[asset] = {"amount": float(amount), "price": price, "value": value}
            total += value
        return rows, total

    @property
    def raw(self):
        """Acceso al cliente ccxt subyacente para usos avanzados."""
        return self._client
