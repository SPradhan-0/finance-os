"""Reusable UI components, cute pastel theme styling, Plotly styling, and disclaimers."""

from __future__ import annotations

import os
import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


SECTOR_COLORS = {
    "Consumer Staples": "#3F8FD2",
    "Technology": "#7168C9",
}

TICKER_COLORS = {
    "PG": "#2563EB",
    "CL": "#4F91D8",
    "KMB": "#79AFE3",
    "MSFT": "#625FC4",
    "ADBE": "#168A8A",
    "CRM": "#7B91C8",
}


def is_read_only_demo() -> bool:
    """Return whether visitor-facing review and control writes should be disabled."""
    env_value = os.getenv("TICKERBELL_READ_ONLY", "false")
    if env_value.strip().lower() in {"1", "true", "yes"}:
        return True
    try:
        secret_value = st.secrets.get("TICKERBELL_READ_ONLY", False)
    except StreamlitSecretNotFoundError:
        secret_value = False
    return str(secret_value).strip().lower() in {"1", "true", "yes"}

CUTE_COLORWAY = ["#3478D4", "#6D8FE0", "#2896A5", "#756CC8", "#4F6E9D", "#A18BC7"]


def inject_cute_theme() -> None:
    """Inject cohesive pastel-atelier CSS styling across cards, sidebar, tabs, and metrics."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Nunito:wght@500;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: #354A65;
        }

        h1, h2, h3, h4 {
            font-family: 'Nunito', 'Plus Jakarta Sans', sans-serif !important;
            color: #233B5D !important;
            letter-spacing: -0.01em;
        }

        /* Soft blue sidebar */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #F2F7FE 0%, #EDF3FD 58%, #EAF5FA 100%) !important;
            border-right: 1px solid #D9E6F5 !important;
        }

        section[data-testid="stSidebar"] a {
            border-radius: 12px !important;
            transition: all 0.18s ease;
        }

        section[data-testid="stSidebar"] a:hover {
            background-color: rgba(68, 126, 196, 0.10) !important;
            transform: translateX(2px);
        }

        /* Cute rounded KPI metric cards */
        div[data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid #DCE8F6;
            border-radius: 18px;
            padding: 0.9rem 1.1rem;
            box-shadow: 0 6px 18px rgba(63, 104, 158, 0.07);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }

        div[data-testid="stMetric"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 24px rgba(139, 92, 246, 0.10);
            border-color: #BFD5F0;
        }

        div[data-testid="stMetricLabel"] {
            font-weight: 600 !important;
            color: #617792 !important;
            font-size: 0.84rem !important;
        }

        div[data-testid="stMetricValue"] {
            font-family: 'Nunito', sans-serif !important;
            font-weight: 800 !important;
            color: #233B5D !important;
        }

        /* Pill-style tabs */
        button[data-baseweb="tab"] {
            border-radius: 999px !important;
            padding: 0.4rem 1rem !important;
            margin-right: 0.35rem !important;
            background-color: #F5F8FD !important;
            border: 1px solid #D9E6F5 !important;
            color: #526A89 !important;
            font-weight: 600 !important;
        }

        button[data-baseweb="tab"][aria-selected="true"] {
            background: linear-gradient(135deg, #6AA5E7, #6577C8) !important;
            color: #FFFFFF !important;
            border-color: transparent !important;
            box-shadow: 0 4px 12px rgba(74, 119, 184, 0.22);
        }

        /* Cute rounded dataframes and alerts */
        div[data-testid="stDataFrame"], div[data-testid="stAlert"] {
            border-radius: 16px !important;
            overflow: hidden;
        }

        /* Pretty primary/download buttons */
        .stButton > button, .stDownloadButton > button {
            border-radius: 999px !important;
            border: 1px solid #BFD4EE !important;
            background: linear-gradient(135deg, #F3F8FE, #EDF2FC) !important;
            color: #355984 !important;
            font-weight: 700 !important;
            padding: 0.45rem 1.2rem !important;
            transition: all 0.18s ease;
        }

        .stButton > button:hover, .stDownloadButton > button:hover {
            background: linear-gradient(135deg, #6AA5E7, #6577C8) !important;
            color: #FFFFFF !important;
            border-color: transparent !important;
            box-shadow: 0 6px 16px rgba(74, 119, 184, 0.20);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str = "", data_badge: str = "GAAP Actuals") -> None:
    """Render a soft blue banner header with a provenance pill badge."""
    inject_cute_theme()
    is_actual = "Actual" in data_badge and "Simulated" not in data_badge
    badge_bg = "#EAF3FD" if is_actual else "#F1F0FC"
    badge_fg = "#35669F" if is_actual else "#625A9B"
    badge_bd = "#C9DDF3" if is_actual else "#D9D5F0"
    badge_icon = "◆" if is_actual else "✦"
    subtitle_html = (
        f'<p style="margin:0.22rem 0 0 0;color:#617792;font-size:0.93rem;">{subtitle}</p>'
        if subtitle else ""
    )

    st.markdown(
        f"""
        <div style="
            display:flex;
            justify-content:space-between;
            align-items:center;
            gap:1rem;
            background: linear-gradient(120deg, #EAF4FF 0%, #F4F7FE 58%, #EDF6FB 100%);
            border: 1px solid #D6E5F5;
            border-radius: 22px;
            padding: 1.05rem 1.35rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 8px 24px rgba(63, 104, 158, 0.08);
        ">
            <div>
                <div style="font-size:0.75rem;font-weight:700;color:#5279AF;letter-spacing:0.14em;text-transform:uppercase;margin-bottom:0.15rem;">
                    TickerBell
                </div>
                <h1 style="margin:0;font-size:1.72rem;font-weight:800;color:#233B5D;">{title}</h1>
                {subtitle_html}
            </div>
            <span style="
                background:{badge_bg};
                color:{badge_fg};
                border:1.5px solid {badge_bd};
                padding:0.35rem 0.85rem;
                border-radius:999px;
                font-size:0.80rem;
                font-weight:700;
                white-space:nowrap;
                box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            ">
                {badge_icon} {data_badge}
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_simulation_disclaimer(context: str = "forecasts and budgets") -> None:
    """Render mandatory separation disclaimer for simulated vs GAAP reported figures."""
    st.info(
        f"The {context} use the assumptions shown and are separate from SEC-reported figures.",
    )


def apply_plotly_theme(fig: go.Figure, title: str = "", y_title: str = "", height: int = 420) -> go.Figure:
    """Apply the TickerBell blue and lavender styling to Plotly charts."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#233B5D", family="Nunito, sans-serif")),
        yaxis_title=y_title,
        height=height,
        template="plotly_white",
        colorway=CUTE_COLORWAY,
        paper_bgcolor="rgba(255,255,255,0.92)",
        plot_bgcolor="rgba(246,250,255,0.88)",
        hovermode="x unified",
        margin=dict(l=44, r=24, t=54, b=42),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(255,255,255,0.7)",
        ),
        font=dict(color="#4E6480", family="Plus Jakarta Sans, sans-serif"),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E5EDF7", zerolinecolor="#C9D9EB")
    fig.update_yaxes(showgrid=True, gridcolor="#E5EDF7", zerolinecolor="#C9D9EB")
    return fig
