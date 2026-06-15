"""Dashboard visual de Safaera.

Ejecutar con:  safaera dashboard   (o)   streamlit run safaera/dashboard/app.py
"""

from __future__ import annotations

import inspect

import pandas as pd
import streamlit as st

from safaera.dashboard import charts as C
from safaera.dashboard import theme as T
from safaera.data.feed import load_ohlcv
from safaera.protection import make_wrappers
from safaera.runner import RunOutput, run_strategy
from safaera.strategies import REGISTRY

st.set_page_config(page_title="Safaera", page_icon="📈", layout="wide")
T.inject()


# --------------------------------------------------------------------------- #
# Cache de datos y backtests
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner="Descargando datos...")
def get_data(symbol, timeframe, since, until, exchange) -> pd.DataFrame:
    return load_ohlcv(symbol=symbol, timeframe=timeframe, since=since, until=until, exchange=exchange)


@st.cache_data(show_spinner="⚙️ Calculando backtest…")
def run_cached(name, _df, symbol, timeframe, cash, fee, slippage, params_items) -> RunOutput:
    return run_strategy(name, _df, symbol, timeframe=timeframe, cash=cash, fee=fee,
                        slippage=slippage, params=dict(params_items))


def run_with_risk(name, df, symbol, timeframe, cash, fee, slippage, params, risk):
    """No cacheado: los managers guardan estado (eventos)."""
    wrappers, managers = make_wrappers(**risk)
    out = run_strategy(name, df, symbol, timeframe=timeframe, cash=cash, fee=fee,
                       slippage=slippage, params=params, wrappers=wrappers)
    return out, managers


def param_inputs(cls, key_prefix: str) -> dict:
    params: dict = {}
    for pname, p in inspect.signature(cls.__init__).parameters.items():
        if pname == "self":
            continue
        d = p.default
        key = f"{key_prefix}_{pname}"
        if isinstance(d, bool):
            params[pname] = st.checkbox(pname, value=d, key=key)
        elif isinstance(d, int):
            params[pname] = int(st.number_input(pname, value=d, step=1, key=key))
        elif isinstance(d, float):
            params[pname] = float(st.number_input(pname, value=d, format="%.4f", key=key))
        elif isinstance(d, str):
            params[pname] = st.text_input(pname, value=d, key=key)
    return params


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def metric_cards(rep, alfa: float | None = None) -> None:
    pf = "∞" if rep.profit_factor == float("inf") else f"{rep.profit_factor:.2f}"
    cards = [
        {"label": "Retorno", "value": pct(rep.total_return),
         "tone": "good" if rep.total_return >= 0 else "bad"},
    ]
    if alfa is not None:
        cards.append({"label": "Alfa vs B&H", "value": f"{alfa * 100:+.1f}%",
                      "tone": "good" if alfa >= 0 else "bad"})
    cards += [
        {"label": "CAGR", "value": pct(rep.cagr)},
        {"label": "Sharpe", "value": f"{rep.sharpe:.2f}",
         "tone": "good" if rep.sharpe >= 1 else ("bad" if rep.sharpe < 0 else "neutral")},
        {"label": "Max Drawdown", "value": pct(rep.max_drawdown), "tone": "bad"},
        {"label": "Exposición", "value": pct(rep.exposure),
         "sub": "% del tiempo invertido"},
        {"label": "Operaciones", "value": str(rep.num_trades)},
        {"label": "Win rate", "value": pct(rep.win_rate)},
        {"label": "Profit factor", "value": pf},
        {"label": "Equity final", "value": f"{rep.final_equity:,.0f}"},
    ]
    T.kpi_row(cards)


# --------------------------------------------------------------------------- #
# Barra lateral
# --------------------------------------------------------------------------- #
with st.sidebar:
    T.hero("Framework de trading · backtesting")
    st.markdown('<div class="sec-title">Datos</div>', unsafe_allow_html=True)
    symbol = st.text_input("Símbolo", value="BTC/USDT")
    exchange = st.text_input("Exchange", value="binance")
    timeframe = st.selectbox("Timeframe", ["1d", "4h", "1h", "15m", "1w"], index=0)
    c1, c2 = st.columns(2)
    since = c1.text_input("Desde", value="2020-01-01")
    until = c2.text_input("Hasta", value="2024-12-31") or None

    st.markdown('<div class="sec-title">Backtest</div>', unsafe_allow_html=True)
    cash = st.number_input("Capital inicial", value=10_000.0, step=1000.0)
    fee = st.number_input("Comisión", value=0.001, format="%.4f")
    slippage = st.number_input("Slippage", value=0.0005, format="%.4f")

try:
    df = get_data(symbol, timeframe, since, until, exchange)
except Exception as exc:  # noqa: BLE001
    st.error(f"Error descargando datos: {exc}")
    st.stop()
if df.empty:
    st.warning("No se obtuvieron datos para esos parámetros.")
    st.stop()
st.sidebar.success(f"{len(df)} barras\n{df.index.min().date()} → {df.index.max().date()}")

tab_strat, tab_cmp, tab_val, tab_paper, tab_hist = st.tabs(
    ["🎯 Estrategia", "⚖️ Comparativa", "🔬 Validación", "📡 Paper", "📚 Historial"]
)


# --------------------------------------------------------------------------- #
# TAB 1: Estrategia + Riesgo
# --------------------------------------------------------------------------- #
with tab_strat:
    left, right = st.columns([1, 3], gap="large")
    with left:
        name = st.selectbox("Estrategia", list(REGISTRY), key="single_name")
        with st.expander("Parámetros", expanded=True):
            params = param_inputs(REGISTRY[name], "single")
        with st.expander("🛡️ Gestión de riesgo  (0 = desactivado)", expanded=False):
            _sl = st.slider("Stop-loss %", 0, 50, 0, key="sl")
            _tp = st.slider("Take-profit %", 0, 100, 0, key="tp")
            _exp = st.slider("Techo de exposición %", 0, 100, 0, key="exp")
            _dd = st.slider("Halt por drawdown %", 0, 60, 0, key="dd")
            sl = _sl / 100 if _sl else None
            tp = _tp / 100 if _tp else None
            exp = _exp / 100 if _exp else None
            dd = _dd / 100 if _dd else None
        show_bench = st.checkbox("Mostrar Buy & Hold en el gráfico", value=True)
        save_clicked = st.button("💾 Guardar run")

    risk = dict(stop_loss=sl, take_profit=tp, max_exposure=exp, max_drawdown=dd)
    has_risk = any(v is not None for v in risk.values())
    cfg = f"{name} · {symbol} · {timeframe}"
    if params:
        cfg += "  ·  " + " ".join(f"{k}={v}" for k, v in params.items())
    if has_risk:
        cfg += "  · 🛡️"
        with st.spinner(f"⚙️ Calculando con riesgo: {cfg}"):
            out, managers = run_with_risk(name, df, symbol, timeframe, cash, fee, slippage, params, risk)
    else:
        # run_cached muestra su propio spinner solo cuando recalcula (cache-miss).
        out = run_cached(name, df, symbol, timeframe, cash, fee, slippage, tuple(params.items()))
        managers = {}

    # Benchmark Buy & Hold (cacheado) para el KPI de alfa y el grafico.
    bench_out = None
    if name != "buy_and_hold":
        bench_out = run_cached("buy_and_hold", df, symbol, timeframe, cash, fee, slippage, ())
    alfa = (out.report.total_return - bench_out.report.total_return) if bench_out else None

    with right:
        from datetime import datetime
        metric_cards(out.report, alfa=alfa)
        st.caption(f"📊 {cfg}  ·  actualizado {datetime.now():%H:%M:%S}")

    if save_clicked:
        from safaera.storage import Store
        events = [(layer, e.kind, e.detail) for layer, m in managers.items() for e in m.events]
        rid = Store().save_backtest(
            strategy=name, symbol=symbol, timeframe=timeframe, params=params,
            cash=cash, fee=fee, slippage=slippage, report=out.report,
            trades=out.result.trades, fills=out.result.fill_log, events=events,
            since=str(df.index.min().date()), until=str(df.index.max().date()))
        st.toast(f"Guardado como run #{rid}")

    bench = bench_out.result.equity_curve if (show_bench and bench_out) else None
    st.plotly_chart(C.equity_curve(out.result.equity_curve, name, bench), width="stretch")
    with st.expander("📉 Precio, operaciones y drawdown", expanded=False):
        st.plotly_chart(C.price_with_trades(df, out.result.fill_log, out.result.equity_curve), width="stretch")

    if managers:
        from collections import Counter
        cols = st.columns(2)
        for col, key in zip(cols, ("risk", "safety")):
            m = managers.get(key)
            with col:
                if m and m.events:
                    counts = Counter(e.kind for e in m.events)
                    st.markdown(f"**[{key}]** " + "  ".join(
                        T.chip(f"{k}: {v}", "warn") for k, v in counts.items()), unsafe_allow_html=True)
                    ev = pd.DataFrame([{"tipo": e.kind, "detalle": e.detail} for e in m.events[-15:]])
                    st.dataframe(ev, width="stretch", hide_index=True)
                elif m:
                    st.caption(f"[{key}] sin eventos en este periodo")

    if out.result.trades:
        with st.expander(f"Operaciones cerradas ({len(out.result.trades)})"):
            tdf = pd.DataFrame([{
                "Entrada": pd.to_datetime(t.entry_time, unit="ms", utc=True),
                "Salida": pd.to_datetime(t.exit_time, unit="ms", utc=True),
                "Qty": round(t.qty, 6), "P.entrada": round(t.entry_price, 2),
                "P.salida": round(t.exit_price, 2), "PnL": round(t.pnl, 2),
                "Ret %": round(t.return_pct * 100, 2),
            } for t in out.result.trades])
            st.dataframe(tdf, width="stretch", hide_index=True)


# --------------------------------------------------------------------------- #
# TAB 2: Comparativa
# --------------------------------------------------------------------------- #
with tab_cmp:
    cc1, cc2, cc3 = st.columns([3, 1.4, 1])
    selected = cc1.multiselect("Estrategias", list(REGISTRY), default=list(REGISTRY))
    sort_by = cc2.selectbox("Ordenar por",
                            ["sharpe", "total_return", "cagr", "max_drawdown", "profit_factor"], index=0)
    cc3.markdown("<div style='height:1.7rem'></div>", unsafe_allow_html=True)
    run_cmp = cc3.button("▶ Ejecutar", type="primary")

    sig = (symbol, timeframe, since, until, tuple(selected), cash, fee, slippage)
    if run_cmp and selected:
        st.session_state["cmp_outs"] = [run_cached(n, df, symbol, timeframe, cash, fee, slippage, ())
                                        for n in selected]
        st.session_state["cmp_sig"] = sig

    outs = st.session_state.get("cmp_outs")
    if not outs:
        st.info("Elige estrategias y pulsa «▶ Ejecutar». (No se corre solo al entrar: ahorra tiempo.)")
    else:
        if st.session_state.get("cmp_sig") != sig:
            st.caption("⚠️ Los parámetros han cambiado desde la última ejecución — vuelve a pulsar «Ejecutar».")
        col_map = {"sharpe": "Sharpe", "total_return": "Retorno %", "cagr": "CAGR %",
                   "max_drawdown": "MaxDD %", "profit_factor": "Profit factor"}
        table = pd.DataFrame([{
            "Estrategia": o.name, "Retorno %": round(o.report.total_return * 100, 1),
            "CAGR %": round(o.report.cagr * 100, 1), "Sharpe": round(o.report.sharpe, 2),
            "MaxDD %": round(o.report.max_drawdown * 100, 1), "Ops": o.report.num_trades,
            "WinRate %": round(o.report.win_rate * 100, 1),
            "Profit factor": round(o.report.profit_factor, 2) if o.report.profit_factor != float("inf") else None,
        } for o in outs]).sort_values(col_map[sort_by], ascending=(sort_by == "max_drawdown")).reset_index(drop=True)

        st.dataframe(table.style.background_gradient(subset=["Sharpe", "Retorno %"], cmap="BuGn"),
                     width="stretch", hide_index=True)
        st.plotly_chart(C.normalized_equities({o.name: o.result.equity_curve for o in outs}), width="stretch")


# --------------------------------------------------------------------------- #
# TAB 3: Validación (walk-forward)
# --------------------------------------------------------------------------- #
with tab_val:
    st.markdown('<div class="sec-title">Walk-forward analysis</div>', unsafe_allow_html=True)
    st.caption("Re-optimiza en ventanas que avanzan y evalúa siempre fuera de muestra. "
               "La diferencia In-sample → Out-of-sample delata el sobreajuste.")
    cva, cvb, cvc = st.columns(3)
    wf_name = cva.selectbox("Estrategia", [n for n in REGISTRY if n not in ("buy_and_hold",)], key="wf_name")
    wf_metric = cvb.selectbox("Métrica", ["sharpe", "total_return", "cagr"], key="wf_metric")
    wf_folds = cvc.slider("Folds", 3, 8, 5, key="wf_folds")

    if st.button("▶ Ejecutar walk-forward", type="primary"):
        from safaera.validation import PARAM_GRIDS, walk_forward
        with st.spinner("Optimizando por ventanas..."):
            wf = walk_forward(wf_name, df, symbol, PARAM_GRIDS.get(wf_name, {}),
                              metric=wf_metric, n_folds=wf_folds, timeframe=timeframe,
                              cash=cash, fee=fee, slippage=slippage)
        st.session_state["wf"] = wf

    wf = st.session_state.get("wf")
    if wf is not None:
        gap = wf.degradation
        tone = "good" if gap < 0.5 else ("warn" if gap < 1.5 else "bad")
        verdict = "ROBUSTA" if gap < 0.5 else ("DUDOSA" if gap < 1.5 else "SOBREAJUSTADA")
        T.kpi_row([
            {"label": "Media In-sample", "value": f"{wf.is_avg:.2f}"},
            {"label": "Media Out-of-sample", "value": f"{wf.oos_avg:.2f}",
             "tone": "good" if wf.oos_avg > 0 else "bad"},
            {"label": "Degradación IS→OOS", "value": f"{wf.degradation:.2f}",
             "tone": "bad" if gap >= 1.5 else "neutral"},
            {"label": "OOS retorno", "value": pct(wf.oos_report.total_return),
             "tone": "good" if wf.oos_report.total_return >= 0 else "bad"},
            {"label": "OOS Sharpe", "value": f"{wf.oos_report.sharpe:.2f}"},
            {"label": "OOS MaxDD", "value": pct(wf.oos_report.max_drawdown), "tone": "bad"},
        ])
        st.markdown("Veredicto: " + T.chip(verdict, tone), unsafe_allow_html=True)
        st.plotly_chart(C.walkforward_is_oos(wf.folds), width="stretch")
        st.plotly_chart(C.equity_curve(wf.oos_equity, "OOS encadenado"), width="stretch")
        fdf = pd.DataFrame([{
            "Fold": f.index, "Test desde": f.test_start.date(), "Test hasta": f.test_end.date(),
            "IS": round(f.is_score, 2), "OOS": round(f.oos_score, 2), "Mejores params": str(f.best_params),
        } for f in wf.folds])
        st.dataframe(fdf, width="stretch", hide_index=True)
    else:
        st.info("Configura y pulsa «Ejecutar walk-forward».")


# --------------------------------------------------------------------------- #
# TAB 4: Paper trading en vivo (testnet)
# --------------------------------------------------------------------------- #
with tab_paper:
    from safaera.dashboard.live import LiveManager
    from safaera.exchange import ExchangeClient

    st.markdown('<div class="sec-title">Paper trading en vivo · Binance testnet</div>', unsafe_allow_html=True)
    st.caption("Cuenta real de testnet (dinero falso) + varios bots concurrentes. Requiere claves en .env.")

    @st.cache_resource(show_spinner=False)
    def _ro_client():
        return ExchangeClient("binance", testnet=True, market="spot")

    @st.cache_data(ttl=20, show_spinner=False)
    def get_portfolio():
        return _ro_client().portfolio("USDT")

    if "mgr" not in st.session_state:
        st.session_state["mgr"] = LiveManager()
    mgr: LiveManager = st.session_state["mgr"]

    # --- Alta de bots ---
    with st.expander("➕ Añadir bot", expanded=not mgr.bots):
        f1, f2, f3 = st.columns(3)
        b_name = f1.text_input("Nombre", value=f"bot{len(mgr.bots) + 1}")
        b_strat = f2.selectbox("Estrategia", list(REGISTRY), key="b_strat")
        b_sym = f3.text_input("Símbolo", value=symbol, key="b_sym")
        g1, g2, g3, g4 = st.columns(4)
        b_tf = g1.selectbox("Timeframe", ["1m", "5m", "15m", "1h"], index=0, key="b_tf")
        b_cash = g2.number_input("Capital", value=1000.0, step=100.0, key="b_cash")
        b_sl = g3.slider("Stop-loss % (0=off)", 0, 50, 0, key="b_sl")
        b_dd = g4.slider("Halt drawdown % (0=off)", 0, 60, 0, key="b_dd")
        if st.button("▶ Lanzar bot", type="primary"):
            if b_name in mgr.bots and mgr.bots[b_name].running:
                st.warning(f"Ya hay un bot '{b_name}' corriendo.")
            else:
                # El hilo arranca en segundo plano; no hace falta st.rerun()
                # (el fragment lo mostrara en el siguiente refresco de 2s).
                mgr.add(b_name, strategy=b_strat, params={}, symbol=b_sym, timeframe=b_tf,
                        cash=b_cash, fee=fee, warmup=120, poll=3.0,
                        risk=dict(stop_loss=(b_sl / 100 if b_sl else None),
                                  max_drawdown=(b_dd / 100 if b_dd else None)))
                st.toast(f"Bot '{b_name}' lanzado")

    @st.fragment(run_every="2s")
    def live_panel():
        # ===== Cuenta real (todos los activos) =====
        st.markdown('<div class="sec-title">💰 Cuenta (testnet)</div>', unsafe_allow_html=True)
        try:
            rows, total = get_portfolio()
        except Exception as exc:  # noqa: BLE001
            st.error(f"No se pudo leer la cuenta: {exc}")
            rows, total = {}, 0.0

        if "acct_baseline" not in st.session_state and total > 0:
            st.session_state["acct_baseline"] = total
        baseline = st.session_state.get("acct_baseline", total)
        delta = total - baseline
        usdt_free = rows.get("USDT", {}).get("amount", 0.0)
        with_value = {a: v for a, v in rows.items() if v["value"] > 0}

        T.kpi_row([
            {"label": "Valor total (USDT)", "value": f"{total:,.2f}"},
            {"label": "P&L sesión", "value": f"{delta:+,.2f}",
             "tone": "good" if delta >= 0 else "bad"},
            {"label": "USDT disponible", "value": f"{usdt_free:,.2f}"},
            {"label": "Activos (valor/total)", "value": f"{len(with_value)}/{len(rows)}"},
        ])
        with st.expander(f"Ver activos ({len(rows)})", expanded=False):
            only_val = st.checkbox("Solo con valor > 0", value=True, key="only_val")
            src = with_value if only_val else rows
            if src:
                adf = pd.DataFrame([
                    {"Activo": a, "Cantidad": round(v["amount"], 8),
                     "Precio (USDT)": round(v["price"], 6) if v["price"] else None,
                     "Valor (USDT)": round(v["value"], 2)}
                    for a, v in src.items()
                ]).sort_values("Valor (USDT)", ascending=False).reset_index(drop=True)
                st.dataframe(adf, width="stretch", hide_index=True, height=240)

        # ===== Bots =====
        st.markdown('<div class="sec-title">🤖 Bots</div>', unsafe_allow_html=True)
        if not mgr.bots:
            st.info("No hay bots. Añade uno arriba.")
            return

        items = list(mgr.bots.items())
        running = [(n, s) for n, s in items if s.running]
        stopped = [(n, s) for n, s in items if not s.running]
        agg_eq = sum(s.state.equity for _, s in items)
        agg_pnl = sum(s.state.pnl for _, s in items)
        T.kpi_row([
            {"label": "Bots activos", "value": f"{len(running)}/{len(items)}"},
            {"label": "Equity total (bots)", "value": f"{agg_eq:,.2f}"},
            {"label": "P&L total (bots)", "value": f"{agg_pnl:+,.2f}",
             "tone": "good" if agg_pnl >= 0 else "bad"},
        ])

        def render_bot(name, sess):
            s = sess.state
            tone = {"en vivo": "good", "error": "bad", "parado": "warn",
                    "conectando": "warn", "deteniendo": "warn"}.get(s.status, "warn")
            with st.container(border=True):
                head, stop_col = st.columns([5, 1])
                head.markdown(
                    f"**{name}** · {s.strategy} · {s.symbol} · {s.timeframe}  "
                    + T.chip(s.status, tone)
                    + (f"  ·  run #{s.run_id}" if s.run_id else ""), unsafe_allow_html=True)
                if stop_col.button("■", key=f"stop_{name}", disabled=not sess.running,
                                   help="Detener este bot"):
                    sess.stop()
                if s.error:
                    st.error(s.error)
                T.kpi_row([
                    {"label": "Última acción", "value": s.last_action},
                    {"label": "Precio", "value": f"{s.last_price:,.2f}" if s.last_price else "—"},
                    {"label": "Posición", "value": f"{s.position:.6f}"},
                    {"label": "Equity", "value": f"{s.equity:,.2f}"},
                    {"label": "P&L", "value": f"{s.pnl:+,.2f} ({s.pnl_pct * 100:+.1f}%)",
                     "tone": "good" if s.pnl >= 0 else "bad"},
                    {"label": "Ops", "value": str(s.n_trades)},
                ])
                bc1, bc2 = st.columns([3, 2])
                if len(s.equity_curve) > 1:
                    eq = pd.Series(s.equity_curve, index=pd.to_datetime(s.times))
                    bc1.plotly_chart(C.equity_curve(eq, "equity"), width="stretch", key=f"eq_{name}")
                if s.events:
                    bc2.dataframe(pd.DataFrame(s.events[-6:], columns=["capa", "tipo", "detalle"]),
                                  width="stretch", hide_index=True)
                if s.log:
                    with st.expander("log"):
                        st.code("\n".join(s.log[-20:]), language=None)

        for name, sess in running:
            render_bot(name, sess)
        if stopped:
            with st.expander(f"Bots detenidos ({len(stopped)})", expanded=False):
                for name, sess in stopped:
                    render_bot(name, sess)

    live_panel()


# --------------------------------------------------------------------------- #
# TAB 5: Historial (persistencia SQLite)
# --------------------------------------------------------------------------- #
with tab_hist:
    from safaera.storage import Store

    store = Store()
    st.markdown('<div class="sec-title">📚 Historial de runs</div>', unsafe_allow_html=True)
    st.caption("Backtests y sesiones de paper guardados en SQLite (sobreviven reinicios).")

    runs = store.list_runs(limit=200)
    if not runs:
        st.info("Aún no hay runs guardados. Pulsa «💾 Guardar run» en la pestaña Estrategia, "
                "lanza un bot, o usa `safaera backtest` (guarda por defecto).")
    else:
        # --- Filtros ---
        ff1, ff2 = st.columns(2)
        strats = sorted({r["strategy"] for r in runs})
        kinds = sorted({r["kind"] for r in runs})
        f_strat = ff1.multiselect("Estrategia", strats, default=strats)
        f_kind = ff2.multiselect("Tipo", kinds, default=kinds)
        runs = [r for r in runs if r["strategy"] in f_strat and r["kind"] in f_kind]
        if not runs:
            st.info("Ningún run con esos filtros.")
            st.stop()

        hdf = pd.DataFrame([{
            "#": r["id"], "Cuándo": r["created_at"], "Tipo": r["kind"], "Estado": r["status"],
            "Estrategia": r["strategy"], "Símbolo": r["symbol"], "TF": r["timeframe"],
            "Retorno %": None if r["total_return"] is None else round(r["total_return"] * 100, 1),
            "Sharpe": None if r["sharpe"] is None else round(r["sharpe"], 2),
            "MaxDD %": None if r["max_drawdown"] is None else round(r["max_drawdown"] * 100, 1),
            "Ops": r["num_trades"], "Equity final": None if r["final_equity"] is None else round(r["final_equity"], 0),
        } for r in runs])
        st.dataframe(hdf, width="stretch", hide_index=True, height=320)

        ids = [r["id"] for r in runs]
        sel = st.selectbox("Ver detalle del run #", ids, key="hist_sel")
        d1, d2, d3 = st.columns([1.4, 1.6, 4])
        if d1.button("🗑️ Borrar run", key="del_run"):
            store.delete_run(sel)
            st.rerun()
        if d2.button("↻ Cargar en Estrategia", key="load_run",
                     help="Copia estrategia y parámetros a la pestaña 🎯 Estrategia"):
            import json
            r = store.get_run(sel)
            st.session_state["single_name"] = r["strategy"]
            for k, v in json.loads(r["params"] or "{}").items():
                st.session_state[f"single_{k}"] = v
            st.toast(f"Run #{sel} cargado en la pestaña Estrategia")
            st.rerun()

        run = store.get_run(sel)
        if run:
            st.markdown(f"**Run #{run['id']}** · {run['strategy']} · {run['symbol']} {run['timeframe']} "
                        f"· params `{run['params']}`")
            trades = store.get_trades(sel)
            events = store.get_events(sel)
            cta, ctb = st.columns(2)
            with cta:
                if trades:
                    tdf = pd.DataFrame(trades)[["entry_time", "exit_time", "qty", "entry_price",
                                                "exit_price", "pnl", "return_pct"]]
                    tdf["entry_time"] = pd.to_datetime(tdf["entry_time"], unit="ms", utc=True)
                    tdf["exit_time"] = pd.to_datetime(tdf["exit_time"], unit="ms", utc=True)
                    st.markdown(f"**Operaciones ({len(trades)})**")
                    st.dataframe(tdf, width="stretch", hide_index=True, height=240)
                else:
                    st.caption("Sin operaciones registradas.")
            with ctb:
                if events:
                    st.markdown(f"**Eventos risk/safety ({len(events)})**")
                    st.dataframe(pd.DataFrame(events)[["layer", "kind", "detail"]],
                                 width="stretch", hide_index=True, height=240)
                else:
                    st.caption("Sin eventos de riesgo/seguridad.")
