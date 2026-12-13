#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive data/freshness.json from curated fees.json for UI + CI."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FEES = DATA / "fees.json"
OUT = DATA / "freshness.json"


def _norm_day(value: object) -> str | None:
    if value is None:
        return None
    s = str(value).strip().replace("-", "")
    if len(s) >= 8 and s[:8].isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return None


def summarize(payload: dict | list) -> dict:
    if isinstance(payload, list):
        items = payload
        generated_on = None
    else:
        items = payload.get("items") or payload.get("products") or []
        generated_on = payload.get("generated_on")

    as_of_values = []
    by_exchange: dict[str, list[str]] = {}
    quality_counts: dict[str, int] = {}
    for row in items:
        if not isinstance(row, dict):
            continue
        day = _norm_day(row.get("as_of"))
        if day:
            as_of_values.append(day)
            ex = str(row.get("exchange") or "?")
            by_exchange.setdefault(ex, []).append(day)
        q = str(row.get("data_quality") or "unknown")
        quality_counts[q] = quality_counts.get(q, 0) + 1

    ex_max = {ex: max(days) for ex, days in by_exchange.items() if days}
    max_as_of = max(as_of_values) if as_of_values else None
    min_as_of = min(as_of_values) if as_of_values else None
    stale = False
    if max_as_of:
        try:
            latest = date.fromisoformat(max_as_of)
            stale = (date.today() - latest).days > 14
        except ValueError:
            stale = False

    return {
        "generated_on": generated_on,
        "summarized_at": datetime.now().isoformat(timespec="seconds"),
        "product_count": len(items),
        "max_as_of": max_as_of,
        "min_as_of": min_as_of,
        "stale": stale,
        "by_exchange_max_as_of": dict(sorted(ex_max.items())),
        "quality_counts": dict(sorted(quality_counts.items())),
    }


def main() -> None:
    payload = json.loads(FEES.read_text(encoding="utf-8"))
    summary = summarize(payload)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"freshness: products={summary['product_count']} "
        f"max_as_of={summary['max_as_of']} stale={summary['stale']}"
    )


if __name__ == "__main__":
    main()
