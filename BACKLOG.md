# Backlog

Ideas y mejoras pendientes, sin orden estricto de prioridad.

## Gestión de riesgo y seguridad
- [x] Módulo `risk/`: position sizing (fracción/riesgo fijo/volatilidad-ATR), stop-loss, take-profit, techo de exposición (`RiskManager`).
- [x] Módulo `safety/`: halt por max drawdown, rate-limit de órdenes, kill switch, chequeos de cordura (`SafetyManager`).
- [x] Conectar risk/safety al bucle live (`paper`) — verificado en testnet (exposure_cap en tiempo real).
- [ ] Trailing stop (stop dinámico que sigue al precio).
- [ ] Sizing por volatilidad usado por defecto en las estrategias (hoy las funciones existen pero las estrategias usan target_percent).
- [ ] Detección de huecos de datos como chequeo de seguridad en live.

## Estrategias (brain)
- [ ] Short-selling: desbloquear ganar en mercados bajistas (el broker ya soporta `qty < 0`, falta que las estrategias abran cortos).
- [ ] Buscar un *edge* real: multi-activo, filtros de régimen de mercado, estrategias menos triviales.
- [ ] Combinación/rotación de estrategias según régimen detectado (cuidado con el sobreajuste).

## Validación y análisis
- [ ] Llevar el walk-forward al dashboard: visualizar IS vs OOS por fold.
- [ ] Validación multi-activo y multi-timeframe.
- [ ] Análisis de sensibilidad de parámetros (heatmaps).

## Ejecución
- [x] Conexión con Binance (testnet) — comando `connect`.
- [x] Feed de datos en tiempo real (`LiveRunner` sondea velas cerradas).
- [x] Live broker con el mismo interfaz que `SimulatedBroker` (`LiveBroker`).
- [x] Paper trading end-to-end (testnet) — comando `paper`, verificado con órdenes reales.
- [x] Registro/persistencia de operaciones, fills, eventos y runs en SQLite (`storage/`).
- [ ] Reanudar un bot tras reinicio (re-adjuntar posición/estado vivo desde la BD; hoy solo se guarda el historial).
- [ ] Reconexión y manejo de errores de red en el bucle live (reintentos).
- [ ] Sincronizar posición contable con el balance real del exchange (hoy es scoped a la estrategia).
- [ ] Órdenes límite y control de slippage real.

## Hallazgos relevantes
- Las estrategias TA simples NO baten a buy&hold de forma robusta fuera de muestra en BTC diario (validado con walk-forward). Antes de operar en real, conviene tener una estrategia con degradación IS→OOS baja y, idealmente, edge demostrable.
