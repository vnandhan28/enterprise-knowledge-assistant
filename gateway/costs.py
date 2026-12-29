"""Estimated cost, and the totals for the usage page. We use a free tier, so nothing is really paid."""

import json
import statistics
from pathlib import Path

from app import config


def estimate(model: str, tokens_in: int, tokens_out: int) -> float:
    """What this call would cost on the paid plan, in dollars. The local model has no price per call."""
    if model != config.BIG_MODEL:
        return 0.0
    return (tokens_in * config.BIG_PRICE_IN + tokens_out * config.BIG_PRICE_OUT) / 1_000_000


def usage(log_file: Path) -> dict:
    """Totals from the log. It only gives counts, so it cannot show who asked what."""
    lines = log_file.read_text(encoding="utf-8").splitlines() if log_file.exists() else []
    rows = [row for row in map(json.loads, lines) if "cached" in row]  # older lines have no gateway fields
    models = {}
    for row in rows:
        name = "cache" if row["cached"] else row["model"] or "no model needed"
        models.setdefault(name, []).append(row["seconds"])
    return {
        "questions": len(rows),
        "estimated_cost": round(sum(row["cost"] for row in rows), 6),
        "cache_hits": sum(row["cached"] for row in rows),
        "fallbacks": sum(row["fallback"] for row in rows),
        "models": [
            {"name": name, "questions": len(seconds), "median_seconds": round(statistics.median(seconds), 1)}
            for name, seconds in sorted(models.items())
        ],
        "price_source": config.PRICE_SOURCE,
    }
