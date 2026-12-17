"""Cached SQLite data loader for the Finance OS Streamlit application."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import DB_PATH
from src.storage.db import read_table


@st.cache_data(ttl=300)
def load_table(table_name: str) -> pd.DataFrame:
    """Load a SQLite table with Streamlit caching."""
    try:
        return read_table(table_name, db_path=DB_PATH)
    except Exception:
        return pd.DataFrame()


def format_billions(val: float | None) -> str:
    """Format a USD dollar figure into billions or millions cleanly."""
    if val is None or pd.isna(val):
        return "N/A"
    abs_v = abs(val)
    if abs_v >= 1e9:
        return f"${val / 1e9:,.2f}B"
    if abs_v >= 1e6:
        return f"${val / 1e6:,.1f}M"
    return f"${val:,.0f}"


def format_pct(val: float | None) -> str:
    """Format a percentage figure."""
    if val is None or pd.isna(val):
        return "N/A"
    return f"{val:.2f}%"
