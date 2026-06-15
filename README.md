# Safaera — Framework de trading automatizado

Framework para **construir, backtestear y evaluar** estrategias de trading de
cripto en Python. Diseñado para que el mismo código de estrategia sirva en
backtest hoy y en paper/live mañana.

## Estado

- [x] Capa de datos (descarga OHLCV vía `ccxt`, caché en parquet)
- [x] Motor de backtest event-driven, sin lookahead (señal al cierre → fill a la apertura siguiente)
- [x] Broker simulado (comisiones + slippage)
- [x] Métricas de evaluación (Sharpe, Sortino, max drawdown, win rate, profit factor…)
- [x] Librería de indicadores (`indicators.py`): SMA, EMA, RSI, Bollinger, MACD, Donchian, ROC, ATR
- [x] 8 estrategias básicas (ver abajo) + comando `compare`
- [x] Dashboard visual interactivo (Streamlit + Plotly), dark mode, 4 paneles: Estrategia (+riesgo), Comparativa, Validación (walk-forward), Paper en vivo
- [x] Validación robusta: train/test split, optimización (grid search) y walk-forward con degradación IS→OOS
- [x] Conexión con Binance (testnet/real) vía ccxt: conectividad, precio en vivo, balance — comando `connect`
- [x] Paper trading end-to-end: `LiveBroker` (mismo interfaz que el simulado) + `LiveRunner` + comando `paper`. La misma estrategia corre en backtest y en vivo sin cambios.
- [x] Capa `risk/`: sizing (fracción/riesgo fijo/volatilidad), stop-loss, take-profit, techo de exposición (`RiskManager`)
- [x] Capa `safety/`: halt por drawdown, rate-limit de órdenes, kill-switch, chequeos de cordura (`SafetyManager`)
- [x] Persistencia SQLite (`storage/`): historial de runs, operaciones, fills y eventos. Backtest guarda por defecto; bots persisten en vivo. Comando `runs` + pestaña Historial.
- [ ] Short-selling (ganar en mercados bajistas)
- [ ] Reanudar bots tras reinicio (hoy se guarda el historial; falta re-adjuntar estado vivo)
- [ ] Paper trading (testnet)
- [ ] Live trading

## Instalación

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

## Uso

```powershell
# Listar estrategias
safaera list

# Backtest de cruce de medias sobre BTC/USDT en velas de 1h
safaera backtest --symbol BTC/USDT --timeframe 1h --since 2023-01-01 `
    --strategy sma_crossover --param fast=20 --param slow=50

# Benchmark comprar y mantener
safaera backtest --strategy buy_and_hold --since 2023-01-01

# Comparar TODAS las estrategias en una tabla, ordenadas por Sharpe
safaera compare --symbol BTC/USDT --timeframe 1d --since 2023-01-01 --sort sharpe

# Dashboard visual interactivo (requiere: pip install -e ".[dashboard]")
safaera dashboard          # abre http://localhost:8501

# Optimizar parámetros + validar en datos nunca vistos (train/test)
safaera optimize --strategy sma_crossover --since 2020-01-01 --metric sharpe

# Walk-forward: re-optimiza por ventanas y mide la degradación IS->OOS
safaera walkforward --strategy bollinger --since 2020-01-01 --until 2024-12-31 --folds 5

# Probar la conexión con Binance (testnet por defecto; --real para cuenta real)
safaera connect --symbol BTC/USDT

# Paper trading en vivo en testnet (misma estrategia que en backtest)
safaera paper --strategy sma_crossover --symbol BTC/USDT --timeframe 1m --param fast=10 --param slow=30

# Backtest con gestión de riesgo y seguridad (stop-loss, halt por drawdown...)
safaera backtest --strategy buy_and_hold --since 2022-01-01 --until 2022-12-31 `
    --stop-loss 0.15 --take-profit 0.30 --max-exposure 1.0 --max-drawdown-halt 0.30
```

## Credenciales

Las claves API se leen de variables de entorno o de un archivo `.env` (que está
en `.gitignore` — **nunca se commitea**). Copia `.env.example` a `.env` y rellena:

```
BINANCE_TESTNET_API_KEY=...      # genéralas en https://testnet.binance.vision/
BINANCE_TESTNET_API_SECRET=...
```

## Estrategias incluidas

| Nombre | Familia | Idea |
|---|---|---|
| `sma_crossover` | Tendencia | Cruce de medias rápida/lenta |
| `macd` | Tendencia | Cruce del histograma MACD |
| `breakout` | Tendencia | Ruptura de canal Donchian (Tortugas) |
| `momentum` | Tendencia | Largo si el retorno de N barras es positivo |
| `rsi` | Reversión | Compra sobrevendido, vende sobrecomprado |
| `bollinger` | Reversión | Compra en banda inferior, sale en la media |
| `buy_and_hold` | Benchmark | Comprar y mantener |
| `dca` | Benchmark | Compras periódicas fijas |

## Arquitectura

```
safaera/
  core/        tipos, broker simulado, motor, contexto de estrategia
  data/        descarga y caché de OHLCV
  metrics/     evaluación de rendimiento
  strategies/  estrategias (registradas por nombre en REGISTRY)
  cli.py       interfaz de línea de comandos
tests/         tests con datos sintéticos (no requieren red)
```

### Cómo escribir una estrategia

```python
from safaera.core.strategy import Strategy, Context

class MiEstrategia(Strategy):
    name = "mi_estrategia"

    def __init__(self, lookback: int = 14):
        self.lookback = lookback

    def on_bar(self, ctx: Context) -> None:
        df = ctx.history(self.lookback)
        if len(df) < self.lookback:
            return
        if df["close"].iloc[-1] > df["close"].mean() and ctx.position.qty <= 0:
            ctx.target_percent(1.0)   # todo dentro
        elif df["close"].iloc[-1] < df["close"].mean() and ctx.position.qty > 0:
            ctx.close()
```

Regístrala en `safaera/strategies/__init__.py` para usarla desde la CLI.

## Aviso

Software educativo para investigación. El backtesting no garantiza resultados
futuros. No es asesoramiento financiero.

## Tests

```powershell
pytest
```
