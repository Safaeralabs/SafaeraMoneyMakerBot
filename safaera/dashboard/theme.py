"""Tema visual del dashboard: paleta, CSS propio y tarjetas KPI."""

from __future__ import annotations

import streamlit as st

# Paleta (fintech oscuro, coherente con .streamlit/config.toml)
ACCENT = "#22d3ee"   # cian
ACCENT2 = "#a78bfa"  # violeta
GOOD = "#22c55e"
BAD = "#ef4444"
WARN = "#f59e0b"
MUTED = "#94a3b8"
BENCH = "#64748b"
CARD = "#172033"
BORDER = "rgba(148,163,184,0.16)"
GRID = "rgba(148,163,184,0.12)"

_CSS = f"""
<style>
  /* Ancho y respiracion */
  .block-container {{ padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1400px; }}
  #MainMenu, footer, header[data-testid="stHeader"] {{ visibility: hidden; }}

  /* Tipografia */
  html, body, [class*="css"] {{ font-feature-settings: "tnum"; }}

  /* Cabecera de marca */
  .safaera-hero {{
    display:flex; align-items:center; gap:.7rem; margin-bottom:.2rem;
  }}
  .safaera-logo {{
    width:34px; height:34px; border-radius:9px;
    background: linear-gradient(135deg, {ACCENT}, {ACCENT2});
    display:flex; align-items:center; justify-content:center;
    font-weight:800; color:#0f172a; font-size:18px;
  }}
  .safaera-title {{ font-size:1.5rem; font-weight:800; letter-spacing:-.02em; }}
  .safaera-sub {{ color:{MUTED}; font-size:.85rem; margin:-.2rem 0 1rem 0; }}

  /* Tarjetas KPI */
  .kpi-grid {{ display:grid; gap:.7rem; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }}
  .kpi {{
    background:{CARD}; border:1px solid {BORDER}; border-radius:14px;
    padding:.8rem .95rem; position:relative; overflow:hidden;
  }}
  .kpi::before {{
    content:""; position:absolute; left:0; top:0; bottom:0; width:3px;
    background:{ACCENT};
  }}
  .kpi.good::before {{ background:{GOOD}; }}
  .kpi.bad::before {{ background:{BAD}; }}
  .kpi-label {{ color:{MUTED}; font-size:.72rem; text-transform:uppercase; letter-spacing:.06em; }}
  .kpi-value {{ font-size:1.35rem; font-weight:750; margin-top:.15rem; line-height:1.1; }}
  .kpi-sub {{ font-size:.72rem; color:{MUTED}; margin-top:.1rem; }}
  .kpi-value.good {{ color:{GOOD}; }}
  .kpi-value.bad {{ color:{BAD}; }}

  /* Chips de veredicto */
  .chip {{ display:inline-block; padding:.18rem .6rem; border-radius:999px;
           font-size:.78rem; font-weight:700; }}
  .chip.good {{ background:rgba(34,197,94,.15); color:{GOOD}; }}
  .chip.warn {{ background:rgba(245,158,11,.15); color:{WARN}; }}
  .chip.bad  {{ background:rgba(239,68,68,.15); color:{BAD}; }}

  /* Tabs mas marcados */
  .stTabs [data-baseweb="tab-list"] {{ gap:.3rem; }}
  .stTabs [data-baseweb="tab"] {{
    background:{CARD}; border:1px solid {BORDER}; border-radius:10px 10px 0 0;
    padding:.4rem .9rem;
  }}
  .stTabs [aria-selected="true"] {{ border-bottom:2px solid {ACCENT}; color:{ACCENT}; }}

  /* Secciones */
  .sec-title {{ font-size:1.02rem; font-weight:700; margin:.4rem 0 .2rem; }}
  hr {{ border-color:{BORDER}; }}
</style>
"""


def inject() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(subtitle: str) -> None:
    st.markdown(
        f'<div class="safaera-hero"><div class="safaera-logo">S</div>'
        f'<div class="safaera-title">Safaera</div></div>'
        f'<div class="safaera-sub">{subtitle}</div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: list[dict]) -> None:
    """items: [{label, value, sub?, tone?}] tone in {neutral, good, bad}."""
    cards = []
    for it in items:
        tone = it.get("tone", "neutral")
        cls = "" if tone == "neutral" else tone
        sub = f'<div class="kpi-sub">{it["sub"]}</div>' if it.get("sub") else ""
        cards.append(
            f'<div class="kpi {cls}"><div class="kpi-label">{it["label"]}</div>'
            f'<div class="kpi-value {cls}">{it["value"]}</div>{sub}</div>'
        )
    st.markdown(f'<div class="kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def chip(text: str, tone: str) -> str:
    return f'<span class="chip {tone}">{text}</span>'
