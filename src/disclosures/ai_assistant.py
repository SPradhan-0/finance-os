"""Optional, strictly grounded AI-assisted disclosure & MD&A helper (Section 9).

Disabled by default unless an external provider and API key are explicitly configured.
Every AI finding links back to a source filing passage, distinguishes interpretations from
extracted facts, and remains unverified until explicitly approved by a human reviewer.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any
import requests

from src.config import DB_PATH
from src.storage.db import db_session


@dataclass(frozen=True)
class AIConfig:
    """Explicit configuration required before any external AI API call is permitted."""

    enabled: bool
    provider: str  # 'none', 'anthropic', 'openai'
    model: str
    api_key: str | None


def get_ai_config() -> AIConfig:
    """Read opt-in AI configuration from environment variables (off by default)."""
    enabled = os.getenv("TICKERBELL_AI_ENABLED", "false").strip().lower() in ("1", "true", "yes")
    provider = os.getenv("TICKERBELL_AI_PROVIDER", "none").strip().lower()
    if provider == "anthropic" and enabled and os.getenv("ANTHROPIC_API_KEY"):
        return AIConfig(
            enabled=True,
            provider="anthropic",
            model=os.getenv("TICKERBELL_AI_MODEL", "claude-3-5-sonnet-latest"),
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )
    if provider == "openai" and enabled and os.getenv("OPENAI_API_KEY"):
        return AIConfig(
            enabled=True,
            provider="openai",
            model=os.getenv("TICKERBELL_AI_MODEL", "gpt-4o-mini"),
            api_key=os.getenv("OPENAI_API_KEY"),
        )
    return AIConfig(enabled=False, provider="none", model="", api_key=None)


def build_grounded_prompt(
    ticker: str,
    form: str,
    accession_number: str,
    filing_url: str,
    task_label: str,
    source_passage: str,
) -> str:
    """Construct a strict source-grounded prompt prohibiting fabrication."""
    clipped = source_passage[:6000]
    return (
        f"You are assisting a financial reporting analyst reviewing {ticker} Form {form} "
        f"(Accession {accession_number}, URL: {filing_url}).\n"
        f"Task: {task_label}.\n"
        "Strict rules:\n"
        "1. Rely ONLY on the provided SEC filing excerpt below.\n"
        "2. Do NOT fabricate numbers, dates, ASC citations, or management explanations.\n"
        "3. Separate observed extracted facts from analytical interpretation.\n"
        "4. Do NOT state an authoritative GAAP compliance conclusion.\n\n"
        f"SOURCE EXCERPT:\n{clipped}"
    )


def summarize_passage_responsibly(
    *,
    ticker: str,
    form: str,
    accession_number: str,
    filing_url: str,
    task_label: str,
    source_passage: str,
) -> dict[str, Any]:
    """Return a source-linked summary using configured AI provider or deterministic fallback."""
    cfg = get_ai_config()
    if not source_passage.strip():
        return {
            "ai_used": False,
            "provider": "none",
            "summary": "No source passage provided.",
            "source_accession": accession_number,
            "source_filing_url": filing_url,
            "source_excerpt": "",
            "confidence": 0.0,
            "requires_human_verification": True,
            "status": "no_source",
        }

    if not cfg.enabled or not cfg.api_key:
        # Deterministic extractive fallback — zero external network transmission
        sentences = [s.strip() for s in source_passage.replace("\n", " ").split(". ") if len(s.split()) >= 6]
        extractive = ". ".join(sentences[:3]).strip()
        if extractive and not extractive.endswith("."):
            extractive += "."
        return {
            "ai_used": False,
            "provider": "deterministic_extractive_fallback",
            "summary": (
                "[Deterministic Extractive Preview — External AI Not Configured] "
                + (extractive[:600] or source_passage[:600])
            ),
            "source_accession": accession_number,
            "source_filing_url": filing_url,
            "source_excerpt": source_passage[:500],
            "confidence": 0.75,
            "requires_human_verification": True,
            "status": "deterministic_preview",
        }

    prompt = build_grounded_prompt(
        ticker=ticker,
        form=form,
        accession_number=accession_number,
        filing_url=filing_url,
        task_label=task_label,
        source_passage=source_passage,
    )

    try:
        if cfg.provider == "anthropic":
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": cfg.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": cfg.model,
                    "max_tokens": 450,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["content"][0]["text"]
        elif cfg.provider == "openai":
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {cfg.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": cfg.model,
                    "max_tokens": 450,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
        else:
            raise ValueError(f"Unsupported provider {cfg.provider!r}")

        return {
            "ai_used": True,
            "provider": cfg.provider,
            "summary": text.strip(),
            "source_accession": accession_number,
            "source_filing_url": filing_url,
            "source_excerpt": source_passage[:500],
            "confidence": 0.70,
            "requires_human_verification": True,
            "status": "ai_unverified",
        }
    except Exception as exc:
        return {
            "ai_used": False,
            "provider": cfg.provider,
            "summary": f"AI call failed ({exc}); inspect original filing passage.",
            "source_accession": accession_number,
            "source_filing_url": filing_url,
            "source_excerpt": source_passage[:500],
            "confidence": 0.0,
            "requires_human_verification": True,
            "status": "ai_error",
        }


def save_disclosure_ai_summary(
    disclosure_id: int,
    summary_text: str,
    ai_status: str = "ai_unverified",
    db_path: Path = DB_PATH,
) -> None:
    """Persist an AI summary on extracted_disclosures without altering raw_text."""
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE extracted_disclosures SET ai_summary = ?, ai_status = ? WHERE disclosure_id = ?;",
            (summary_text, ai_status, disclosure_id),
        )


def verify_mda_ai_interpretation(ref_id: int, verified: bool = True, db_path: Path = DB_PATH) -> None:
    """Mark an MD&A AI interpretation as explicitly verified (or unverified) by a human."""
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE mda_financial_references SET ai_verified = ? WHERE ref_id = ?;",
            (1 if verified else 0, ref_id),
        )
