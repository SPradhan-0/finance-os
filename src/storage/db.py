"""SQLite database connection, schema management, and table read/write helpers."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator
import pandas as pd

from src.config import DB_PATH


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and WAL mode enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager that commits on success and closes connection cleanly."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_schema(db_path: Path = DB_PATH) -> None:
    """Create core relational schema tables if they do not exist."""
    ddl = """
    CREATE TABLE IF NOT EXISTS companies (
        ticker TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        cik TEXT NOT NULL,
        sector TEXT NOT NULL,
        industry TEXT NOT NULL,
        fiscal_year_end_month INTEGER NOT NULL,
        currency TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS ingestion_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_key TEXT NOT NULL,
        dataset TEXT NOT NULL,
        status TEXT NOT NULL,
        source_url TEXT NOT NULL,
        retrieved_at TEXT NOT NULL,
        file_path TEXT,
        record_count INTEGER,
        error TEXT
    );

    CREATE TABLE IF NOT EXISTS sec_filings (
        ticker TEXT NOT NULL,
        accession_number TEXT NOT NULL,
        form TEXT NOT NULL,
        filing_date TEXT NOT NULL,
        report_date TEXT,
        primary_document TEXT,
        PRIMARY KEY (ticker, accession_number)
    );
    """
    with db_session(db_path) as conn:
        conn.executescript(ddl)
    from src.storage.migrations import apply_migrations

    apply_migrations(db_path)


def upsert_dataframe(
    df: pd.DataFrame,
    table_name: str,
    conflict_cols: list[str],
    db_path: Path = DB_PATH,
) -> int:
    """Upsert DataFrame rows into an existing SQLite table without dropping it."""
    if df.empty:
        return 0
    cols = list(df.columns)
    placeholders = ", ".join(["?"] * len(cols))
    col_list = ", ".join(f'"{c}"' for c in cols)
    conflict_list = ", ".join(f'"{c}"' for c in conflict_cols)
    update_cols = [c for c in cols if c not in conflict_cols]
    if update_cols:
        update_clause = ", ".join(f'"{c}" = excluded."{c}"' for c in update_cols)
        sql = (
            f'INSERT INTO "{table_name}" ({col_list}) VALUES ({placeholders}) '
            f'ON CONFLICT({conflict_list}) DO UPDATE SET {update_clause};'
        )
    else:
        sql = (
            f'INSERT INTO "{table_name}" ({col_list}) VALUES ({placeholders}) '
            f'ON CONFLICT({conflict_list}) DO NOTHING;'
        )
    records = [
        tuple(None if pd.isna(v) else v for v in row)
        for row in df.itertuples(index=False, name=None)
    ]
    with db_session(db_path) as conn:
        conn.executemany(sql, records)
    return len(records)


def write_dataframe(
    df: pd.DataFrame,
    table_name: str,
    db_path: Path = DB_PATH,
    if_exists: str = "replace",
) -> None:
    """Persist a pandas DataFrame into SQLite cleanly."""
    with db_session(db_path) as conn:
        df.to_sql(table_name, conn, if_exists=if_exists, index=False)


def read_table(
    table_name: str,
    db_path: Path = DB_PATH,
    where_clause: str | None = None,
    params: tuple = (),
) -> pd.DataFrame:
    """Load a SQLite table into a pandas DataFrame."""
    query = f"SELECT * FROM {table_name}"
    if where_clause:
        query += f" WHERE {where_clause}"
    with db_session(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def list_tables(db_path: Path = DB_PATH) -> list[str]:
    """Return all user table names in the SQLite database."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
    return [r[0] for r in rows]
