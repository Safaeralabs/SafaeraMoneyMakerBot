"""Linea de comandos de Safaera.

Ejemplos:
  safaera backtest --symbol BTC/USDT --timeframe 1h --since 2023-01-01 \
      --strategy sma_crossover --param fast=20 --param slow=50
  safaera list
"""

from __future__ import annotations

import argparse
import sys

from safaera.core.engine import BacktestEngine
from safaera.data.feed import bars_from_df, load_ohlcv
from safaera.metrics.performance import evaluate
from safaera.strategies import REGISTRY


def _parse_params(pairs: list[str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for p in pairs or []:
        if "=" not in p:
            raise SystemExit(f"Parametro invalido '{p}', usa clave=valor")
        k, v = p.split("=", 1)
        out[k] = _cast(v)
    return out


def _cast(v: str) -> object:
    for fn in (int, float):
        try:
            return fn(v)
        except ValueError:
            pass
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def cmd_backtest(args: argparse.Namespace) -> int:
    if args.strategy not in REGISTRY:
        print(f"Estrategia desconocida: {args.strategy}", file=sys.stderr)
        print(f"Disponibles: {', '.join(REGISTRY)}", file=sys.stderr)
        return 1

    print(f"Descargando {args.symbol} {args.timeframe} desde {args.since}...")
    df = load_ohlcv(
        symbol=args.symbol,
        timeframe=args.timeframe,
        since=args.since,
        until=args.until,
        exchange=args.exchange,
    )
    if df.empty:
        print("No se obtuvieron datos.", file=sys.stderr)
        return 1
    print(f"  {len(df)} barras  ({df.index.min()}  ->  {df.index.max()})")

    bars = bars_from_df(df, args.symbol)
    strategy = REGISTRY[args.strategy](**_parse_params(args.param))

    wrappers, managers = _build_wrappers(args)
    engine = BacktestEngine(
        cash=args.cash, fee_rate=args.fee, slippage=args.slippage
    )
    result = engine.run(strategy, bars, wrappers=wrappers)
    report = evaluate(result.equity_curve, result.trades, timeframe=args.timeframe)

    print(f"\n=== Resultado: {args.strategy} sobre {args.symbol} ===")
    print(report.render())
    _report_events(managers)

    if not args.no_save:
        from safaera.storage import Store
        events = [(layer, e.kind, e.detail) for layer, m in managers.items() for e in m.events]
        run_id = Store().save_backtest(
            strategy=args.strategy, symbol=args.symbol, timeframe=args.timeframe,
            params=_parse_params(args.param), cash=args.cash, fee=args.fee, slippage=args.slippage,
            report=report, trades=result.trades, fills=result.fill_log, events=events,
            since=args.since, until=args.until)
        print(f"\nGuardado como run #{run_id}  (ver: safaera runs)")
    return 0


def _build_wrappers(args: argparse.Namespace):
    """Construye los envoltorios risk/safety segun las flags. Devuelve
    (wrappers, managers) donde managers permite inspeccionar eventos despues."""
    from safaera.risk import RiskManager
    from safaera.safety import SafetyManager

    wrappers = []
    managers = {}

    use_safety = args.max_drawdown_halt is not None or args.max_orders is not None
    if use_safety:
        def safety_factory(b):
            m = SafetyManager(b, max_drawdown=args.max_drawdown_halt,
                              max_orders_per_window=args.max_orders, window_bars=args.orders_window)
            managers["safety"] = m
            return m
        wrappers.append(safety_factory)  # mas interno (junto al broker)

    use_risk = any(v is not None for v in (args.stop_loss, args.take_profit, args.max_exposure))
    if use_risk:
        def risk_factory(b):
            m = RiskManager(b, stop_loss=args.stop_loss, take_profit=args.take_profit,
                           max_exposure=args.max_exposure, cooldown=args.cooldown)
            managers["risk"] = m
            return m
        wrappers.append(risk_factory)  # mas externo (junto a la estrategia)

    return wrappers, managers


def _report_events(managers: dict) -> None:
    from collections import Counter

    for name in ("risk", "safety"):
        m = managers.get(name)
        if not m or not m.events:
            continue
        counts = Counter(e.kind for e in m.events)
        summary = ", ".join(f"{k}={v}" for k, v in counts.items())
        print(f"\n[{name}] {len(m.events)} eventos: {summary}")


def cmd_compare(args: argparse.Namespace) -> int:
    names = args.strategies or list(REGISTRY)
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        print(f"Estrategias desconocidas: {', '.join(unknown)}", file=sys.stderr)
        return 1

    print(f"Descargando {args.symbol} {args.timeframe} desde {args.since}...")
    df = load_ohlcv(
        symbol=args.symbol,
        timeframe=args.timeframe,
        since=args.since,
        until=args.until,
        exchange=args.exchange,
    )
    if df.empty:
        print("No se obtuvieron datos.", file=sys.stderr)
        return 1
    bars = bars_from_df(df, args.symbol)
    print(f"  {len(df)} barras  ({df.index.min().date()} -> {df.index.max().date()})\n")

    rows = []
    for name in names:
        engine = BacktestEngine(cash=args.cash, fee_rate=args.fee, slippage=args.slippage)
        result = engine.run(REGISTRY[name](), bars)
        rep = evaluate(result.equity_curve, result.trades, timeframe=args.timeframe)
        rows.append((name, rep))

    rows.sort(key=lambda r: getattr(r[1], args.sort), reverse=True)

    header = f"{'Estrategia':<16}{'Retorno':>10}{'CAGR':>9}{'Sharpe':>8}{'MaxDD':>9}{'Ops':>6}{'WinRate':>9}{'PF':>7}"
    print(header)
    print("-" * len(header))
    for name, r in rows:
        print(
            f"{name:<16}{r.total_return * 100:>9.1f}%{r.cagr * 100:>8.1f}%"
            f"{r.sharpe:>8.2f}{r.max_drawdown * 100:>8.1f}%{r.num_trades:>6}"
            f"{r.win_rate * 100:>8.1f}%{r.profit_factor:>7.2f}"
        )
    print(f"\n(ordenado por {args.sort}, desc)")
    return 0


def _load_for(args: argparse.Namespace):
    print(f"Descargando {args.symbol} {args.timeframe} desde {args.since}...")
    df = load_ohlcv(
        symbol=args.symbol, timeframe=args.timeframe,
        since=args.since, until=args.until, exchange=args.exchange,
    )
    if df.empty:
        print("No se obtuvieron datos.", file=sys.stderr)
        return None
    print(f"  {len(df)} barras ({df.index.min().date()} -> {df.index.max().date()})\n")
    return df


def cmd_optimize(args: argparse.Namespace) -> int:
    from safaera.validation import PARAM_GRIDS, optimize, train_test_split

    if args.strategy not in REGISTRY:
        print(f"Estrategia desconocida: {args.strategy}", file=sys.stderr)
        return 1
    df = _load_for(args)
    if df is None:
        return 1
    grid = PARAM_GRIDS.get(args.strategy, {})

    train, test = train_test_split(df, args.train_ratio)
    opt = optimize(
        args.strategy, train, args.symbol, grid, metric=args.metric,
        timeframe=args.timeframe, cash=args.cash, fee=args.fee, slippage=args.slippage,
    )
    print(f"=== Optimizacion de {args.strategy} (metrica: {args.metric}) ===")
    print(f"Mejores params (in-sample): {opt.best_params}  ->  {args.metric}={opt.best_score:.2f}\n")
    print(opt.render(top=args.top))

    # Validacion honesta: aplicar esos params al tramo de test nunca visto.
    from safaera.runner import run_strategy

    test_out = run_strategy(
        args.strategy, test, args.symbol, params=opt.best_params,
        timeframe=args.timeframe, cash=args.cash, fee=args.fee, slippage=args.slippage,
    )
    oos = float(getattr(test_out.report, args.metric))
    print(f"\n--- Validacion out-of-sample (test, {int((1-args.train_ratio)*100)}% final) ---")
    print(f"{args.metric}: in-sample={opt.best_score:.2f}  out-of-sample={oos:.2f}")
    gap = opt.best_score - oos
    verdict = "OK" if gap < 0.5 else ("SOSPECHOSO" if gap < 1.5 else "PROBABLE SOBREAJUSTE")
    print(f"Degradacion IS->OOS={gap:.2f}  =>  {verdict}")
    return 0


def cmd_walkforward(args: argparse.Namespace) -> int:
    from safaera.validation import PARAM_GRIDS, walk_forward

    if args.strategy not in REGISTRY:
        print(f"Estrategia desconocida: {args.strategy}", file=sys.stderr)
        return 1
    df = _load_for(args)
    if df is None:
        return 1
    grid = PARAM_GRIDS.get(args.strategy, {})

    wf = walk_forward(
        args.strategy, df, args.symbol, grid, metric=args.metric,
        n_folds=args.folds, initial_train=args.initial_train,
        timeframe=args.timeframe, cash=args.cash, fee=args.fee, slippage=args.slippage,
    )
    print(f"=== Walk-forward de {args.strategy} ({args.folds} folds, metrica: {args.metric}) ===")
    print(wf.render())
    gap = wf.degradation
    verdict = "ROBUSTA" if gap < 0.5 else ("DUDOSA" if gap < 1.5 else "SOBREAJUSTADA")
    print(f"\nVeredicto: {verdict} (degradacion {gap:.2f})")
    return 0


def cmd_connect(args: argparse.Namespace) -> int:
    from safaera.exchange import ExchangeClient

    testnet = not args.real
    env = "TESTNET (dinero falso)" if testnet else "CUENTA REAL"
    print(f"Conectando a {args.exchange} [{env}] mercado={args.market} ...")
    try:
        client = ExchangeClient(args.exchange, testnet=testnet, market=args.market)
        client.ping()
    except Exception as exc:  # noqa: BLE001
        print(f"  [X] Error de conexion: {exc}", file=sys.stderr)
        return 1

    print("  [OK] Conectividad OK")
    try:
        print(f"  Hora servidor: {client.server_time()}")
        print(f"  Precio {args.symbol}: {client.price(args.symbol)}")
    except Exception as exc:  # noqa: BLE001
        print(f"  (aviso al leer mercado: {exc})")

    if client.authenticated:
        try:
            bals = client.balances()
            print("  [OK] Credenciales validas. Balances (no cero):")
            if bals:
                for asset, amount in bals.items():
                    print(f"      {asset}: {amount}")
            else:
                print("      (cuenta vacia)")
        except Exception as exc:  # noqa: BLE001
            print(f"  [X] Error leyendo balance: {exc}", file=sys.stderr)
            return 1
    else:
        print("  (sin credenciales: solo endpoints publicos)")
        print("  Define las claves en .env o variables de entorno - ver .env.example")
    return 0


def cmd_paper(args: argparse.Namespace) -> int:
    from safaera.exchange import ExchangeClient, LiveBroker, LiveRunner

    if args.strategy not in REGISTRY:
        print(f"Estrategia desconocida: {args.strategy}", file=sys.stderr)
        return 1

    testnet = not args.real
    env = "TESTNET (dinero falso)" if testnet else "CUENTA REAL"
    if not testnet:
        print("¡ATENCION! Vas a operar con DINERO REAL.", file=sys.stderr)

    client = ExchangeClient(args.exchange, testnet=testnet, market="spot")
    if not client.authenticated:
        print("Sin credenciales. Configura .env (ver .env.example).", file=sys.stderr)
        return 1

    strategy = REGISTRY[args.strategy](**_parse_params(args.param))

    # Mismas capas risk/safety que en backtest, ahora sobre el broker LIVE.
    broker = LiveBroker(client, args.symbol, cash=args.cash, fee_rate=args.fee)
    wrappers, managers = _build_wrappers(args)
    for wrap in wrappers:
        broker = wrap(broker)
    runner = LiveRunner(strategy, broker, client, args.symbol, timeframe=args.timeframe, warmup=args.warmup)

    print(f"=== Paper trading: {args.strategy} sobre {args.symbol} {args.timeframe} [{env}] ===")
    print(f"Capital (contable): {args.cash}  |  Ctrl+C para parar")
    if managers:
        print(f"Protecciones activas: {', '.join(managers)}")
    print("Calentando indicadores con historico...")

    seen = {"risk": 0, "safety": 0}

    def on_bar(r: LiveRunner, bar) -> None:
        from datetime import datetime, timezone
        t = datetime.fromtimestamp(bar.timestamp / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
        pos = r.broker.position
        print(f"[{t}] close={bar.close:.2f}  pos={pos.qty:.6f}  "
              f"cash={r.broker.cash:.2f}  equity={r.broker.equity:.2f}  ops={len(r.broker.trades)}")
        # Avisa de cualquier evento de riesgo/seguridad nuevo en esta barra.
        for name, m in managers.items():
            new = m.events[seen[name]:]
            for ev in new:
                print(f"    >> [{name}] {ev.kind}: {ev.detail}")
            seen[name] = len(m.events)

    try:
        runner.run(max_bars=args.bars, poll=args.poll, on_bar=on_bar)
    except KeyboardInterrupt:
        print("\nDetenido por el usuario.")
    print(f"\nEquity final (contable): {broker.equity:.2f}  | operaciones: {len(broker.trades)}")
    _report_events(managers)
    return 0


def cmd_runs(args: argparse.Namespace) -> int:
    from safaera.storage import Store

    store = Store()
    if args.run is not None:
        run = store.get_run(args.run)
        if not run:
            print(f"No existe el run #{args.run}", file=sys.stderr)
            return 1
        print(f"=== Run #{run['id']}  [{run['kind']}/{run['status']}] ===")
        print(f"{run['strategy']} sobre {run['symbol']} {run['timeframe']}  params={run['params']}")
        print(f"creado: {run['created_at']}  ({run['since']} -> {run['until']})")
        def f(x, p=False):
            return "—" if x is None else (f"{x * 100:.1f}%" if p else f"{x:.2f}")
        print(f"retorno={f(run['total_return'], True)}  sharpe={f(run['sharpe'])}  "
              f"maxDD={f(run['max_drawdown'], True)}  ops={run['num_trades']}  "
              f"equity_final={f(run['final_equity'])}")
        trades = store.get_trades(args.run)
        if trades:
            print(f"\nOperaciones ({len(trades)}):")
            for t in trades[:args.top]:
                print(f"  pnl={t['pnl']:+.2f}  ret={t['return_pct'] * 100:+.1f}%  "
                      f"{t['entry_price']:.2f} -> {t['exit_price']:.2f}")
        return 0

    runs = store.list_runs(limit=args.limit)
    if not runs:
        print("No hay runs guardados todavia. Ejecuta un backtest.")
        return 0
    print(f"{'#':>4} {'cuando':<20}{'tipo':<10}{'estrategia':<15}{'simbolo':<11}{'tf':<5}"
          f"{'retorno':>9}{'sharpe':>8}{'maxDD':>9}{'ops':>5}")
    print("-" * 95)
    for r in runs:
        def g(x, p=False):
            return "—" if x is None else (f"{x * 100:.1f}%" if p else f"{x:.2f}")
        print(f"{r['id']:>4} {r['created_at']:<20}{r['kind']:<10}{r['strategy']:<15}"
              f"{r['symbol']:<11}{r['timeframe']:<5}{g(r['total_return'], True):>9}"
              f"{g(r['sharpe']):>8}{g(r['max_drawdown'], True):>9}{r['num_trades'] or 0:>5}")
    return 0


def cmd_list(_: argparse.Namespace) -> int:
    print("Estrategias disponibles:")
    for name in REGISTRY:
        print(f"  - {name}")
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    import subprocess
    from pathlib import Path

    app = Path(__file__).resolve().parent / "dashboard" / "app.py"
    cmd = [sys.executable, "-m", "streamlit", "run", str(app),
           "--server.port", str(args.port)]
    print(f"Lanzando dashboard en http://localhost:{args.port} ...")
    return subprocess.call(cmd)


def _add_risk_safety_args(p: argparse.ArgumentParser) -> None:
    # Riesgo (capa RiskManager)
    p.add_argument("--stop-loss", dest="stop_loss", type=float, default=None,
                   help="cierra si cae esta fraccion desde la entrada (ej. 0.05 = 5%%)")
    p.add_argument("--take-profit", dest="take_profit", type=float, default=None,
                   help="cierra si sube esta fraccion (ej. 0.10 = 10%%)")
    p.add_argument("--max-exposure", dest="max_exposure", type=float, default=None,
                   help="techo de exposicion (1.0 = 100%% del equity)")
    p.add_argument("--cooldown", type=int, default=1, help="barras de bloqueo tras un stop")
    # Seguridad (capa SafetyManager)
    p.add_argument("--max-drawdown-halt", dest="max_drawdown_halt", type=float, default=None,
                   help="frena nuevas entradas si el drawdown supera esto (ej. 0.25)")
    p.add_argument("--max-orders", dest="max_orders", type=int, default=None,
                   help="maximo de ordenes por ventana")
    p.add_argument("--orders-window", dest="orders_window", type=int, default=60,
                   help="tamano de la ventana (en barras) para --max-orders")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="safaera", description="Framework de trading")
    sub = parser.add_subparsers(dest="command", required=True)

    bt = sub.add_parser("backtest", help="Ejecuta un backtest")
    bt.add_argument("--symbol", default="BTC/USDT")
    bt.add_argument("--timeframe", default="1h")
    bt.add_argument("--since", default="2023-01-01")
    bt.add_argument("--until", default=None)
    bt.add_argument("--exchange", default="binance")
    bt.add_argument("--strategy", required=True)
    bt.add_argument("--param", action="append", default=[], help="clave=valor (repetible)")
    bt.add_argument("--cash", type=float, default=10_000.0)
    bt.add_argument("--fee", type=float, default=0.001)
    bt.add_argument("--slippage", type=float, default=0.0005)
    _add_risk_safety_args(bt)
    bt.add_argument("--no-save", dest="no_save", action="store_true",
                    help="no guardar el resultado en la base de datos")
    bt.set_defaults(func=cmd_backtest)

    cmp = sub.add_parser("compare", help="Compara varias estrategias en una tabla")
    cmp.add_argument("--symbol", default="BTC/USDT")
    cmp.add_argument("--timeframe", default="1d")
    cmp.add_argument("--since", default="2023-01-01")
    cmp.add_argument("--until", default=None)
    cmp.add_argument("--exchange", default="binance")
    cmp.add_argument(
        "--strategies", nargs="*", default=None,
        help="Nombres a comparar (por defecto: todas)",
    )
    cmp.add_argument("--cash", type=float, default=10_000.0)
    cmp.add_argument("--fee", type=float, default=0.001)
    cmp.add_argument("--slippage", type=float, default=0.0005)
    cmp.add_argument(
        "--sort", default="sharpe",
        choices=["total_return", "cagr", "sharpe", "max_drawdown", "profit_factor"],
        help="Metrica de ordenacion",
    )
    cmp.set_defaults(func=cmd_compare)

    def add_data_args(p):
        p.add_argument("--symbol", default="BTC/USDT")
        p.add_argument("--timeframe", default="1d")
        p.add_argument("--since", default="2022-01-01")
        p.add_argument("--until", default=None)
        p.add_argument("--exchange", default="binance")
        p.add_argument("--cash", type=float, default=10_000.0)
        p.add_argument("--fee", type=float, default=0.001)
        p.add_argument("--slippage", type=float, default=0.0005)

    opt = sub.add_parser("optimize", help="Grid search + validacion out-of-sample (train/test)")
    add_data_args(opt)
    opt.add_argument("--strategy", required=True)
    opt.add_argument("--metric", default="sharpe",
                     choices=["sharpe", "total_return", "cagr", "max_drawdown", "profit_factor"])
    opt.add_argument("--train-ratio", dest="train_ratio", type=float, default=0.7)
    opt.add_argument("--top", type=int, default=10)
    opt.set_defaults(func=cmd_optimize)

    wf = sub.add_parser("walkforward", help="Walk-forward analysis (re-optimiza por ventanas)")
    add_data_args(wf)
    wf.add_argument("--strategy", required=True)
    wf.add_argument("--metric", default="sharpe",
                    choices=["sharpe", "total_return", "cagr", "max_drawdown", "profit_factor"])
    wf.add_argument("--folds", type=int, default=5)
    wf.add_argument("--initial-train", dest="initial_train", type=float, default=0.5)
    wf.set_defaults(func=cmd_walkforward)

    conn = sub.add_parser("connect", help="Prueba la conexión con el exchange (testnet por defecto)")
    conn.add_argument("--exchange", default="binance")
    conn.add_argument("--symbol", default="BTC/USDT")
    conn.add_argument("--market", default="spot", choices=["spot", "future"])
    conn.add_argument("--real", action="store_true",
                      help="Usar la CUENTA REAL en vez de testnet (¡cuidado!)")
    conn.set_defaults(func=cmd_connect)

    paper = sub.add_parser("paper", help="Paper trading en vivo (testnet por defecto)")
    paper.add_argument("--strategy", required=True)
    paper.add_argument("--symbol", default="BTC/USDT")
    paper.add_argument("--timeframe", default="1m")
    paper.add_argument("--exchange", default="binance")
    paper.add_argument("--param", action="append", default=[], help="clave=valor (repetible)")
    paper.add_argument("--cash", type=float, default=10_000.0)
    paper.add_argument("--fee", type=float, default=0.001)
    paper.add_argument("--warmup", type=int, default=200, help="velas de calentamiento")
    paper.add_argument("--bars", type=int, default=None, help="parar tras N barras (por defecto: indefinido)")
    paper.add_argument("--poll", type=float, default=3.0, help="segundos entre sondeos")
    paper.add_argument("--real", action="store_true", help="CUENTA REAL en vez de testnet (¡cuidado!)")
    _add_risk_safety_args(paper)
    paper.set_defaults(func=cmd_paper)

    runs = sub.add_parser("runs", help="Lista o muestra runs guardados (historial)")
    runs.add_argument("--run", type=int, default=None, help="ver el detalle de un run por id")
    runs.add_argument("--limit", type=int, default=30)
    runs.add_argument("--top", type=int, default=10, help="nº de operaciones a mostrar con --run")
    runs.set_defaults(func=cmd_runs)

    ls = sub.add_parser("list", help="Lista las estrategias")
    ls.set_defaults(func=cmd_list)

    dash = sub.add_parser("dashboard", help="Lanza el dashboard visual (Streamlit)")
    dash.add_argument("--port", type=int, default=8501)
    dash.set_defaults(func=cmd_dashboard)

    return parser


def _force_utf8_output() -> None:
    """La consola de Windows (cp1252) revienta con caracteres no-ASCII.
    Forzamos UTF-8 en stdout/stderr para evitar UnicodeEncodeError."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
