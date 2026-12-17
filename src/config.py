"""Configuration loader and path management for Finance OS."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
COMPANIES_YAML = PROJECT_ROOT / "companies.yaml"
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
RAW_SEC_DIR = RAW_DATA_DIR / "sec"
RAW_FRED_DIR = RAW_DATA_DIR / "fred"
RAW_MARKET_DIR = RAW_DATA_DIR / "market"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
DB_PATH = PROCESSED_DATA_DIR / "finance_os.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
DOCS_DIR = PROJECT_ROOT / "docs"


@dataclass(frozen=True)
class CompanyConfig:
    """Configuration record for a tracked public company."""

    ticker: str
    name: str
    cik: str
    sector: str
    industry: str
    fiscal_year_end_month: int
    currency: str = "USD"


@dataclass(frozen=True)
class MacroSeriesConfig:
    """Configuration record for a FRED macroeconomic series."""

    series_id: str
    name: str
    category: str
    frequency: str
    units: str
    transformation: str


def ensure_directories() -> None:
    """Create all required project directories if they do not exist."""
    for directory in (
        RAW_SEC_DIR,
        RAW_FRED_DIR,
        RAW_MARKET_DIR,
        PROCESSED_DATA_DIR,
        OUTPUTS_DIR,
        DOCS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def load_yaml_config(path: Path = COMPANIES_YAML) -> dict[str, Any]:
    """Load the YAML universe configuration."""
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def get_project_settings(path: Path = COMPANIES_YAML) -> dict[str, Any]:
    """Return project-level settings from companies.yaml."""
    cfg = load_yaml_config(path)
    return cfg.get("project", {})


def get_companies(path: Path = COMPANIES_YAML) -> list[CompanyConfig]:
    """Return all configured companies as CompanyConfig objects."""
    cfg = load_yaml_config(path)
    return [CompanyConfig(**item) for item in cfg.get("companies", [])]


def get_macro_series(path: Path = COMPANIES_YAML) -> list[MacroSeriesConfig]:
    """Return all configured macroeconomic series."""
    cfg = load_yaml_config(path)
    return [MacroSeriesConfig(**item) for item in cfg.get("macro_series", [])]
