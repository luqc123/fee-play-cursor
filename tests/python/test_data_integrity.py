"""Validate curated JSON used by the static site."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def load(name: str):
    path = DATA / name
    assert path.exists(), f"missing {path}"
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def test_fees_json_shape_and_items():
    payload = load("fees.json")
    assert isinstance(payload, dict)
    assert "generated_on" in payload
    items = payload.get("items") or payload.get("products")
    assert isinstance(items, list) and len(items) >= 50
    for row in items[:20]:
        assert row.get("exchange")
        assert row.get("product_code")
        assert row.get("fee_open") is not None
        assert row.get("data_quality") in {
            "official",
            "broker_proxy",
            "mixed",
            None,
        } or isinstance(row.get("data_quality"), str)


def test_fees_as_of_looks_like_date():
    items = load("fees.json")["items"]
    dated = [p for p in items if p.get("as_of")]
    assert dated
    for p in dated[:30]:
        s = str(p["as_of"]).replace("-", "")
        assert len(s) >= 8 and s[:8].isdigit()


def test_spot_fees_json():
    payload = load("spot_fees.json")
    assert payload.get("as_of")
    products = payload.get("products")
    assert isinstance(products, list) and len(products) >= 5
    for p in products:
        assert p.get("id")
        assert p.get("asset_class")


def test_brokers_fee_models_json():
    payload = load("brokers_fee_models.json")
    assert len(payload.get("brokers") or []) >= 10
    tiers = payload.get("client_tiers", {}).get("tiers") or []
    ids = {t["id"] for t in tiers}
    assert {"retail", "quant_pb"}.issubset(ids)
    for b in payload["brokers"]:
        assert b.get("id") and b.get("name") and b.get("type") in {"securities", "futures"}


def test_freshness_json_present():
    data = load("freshness.json")
    assert data.get("product_count", 0) >= 50
    assert data.get("max_as_of")


def test_summarize_freshness_script():
    from scripts.summarize_freshness import summarize

    payload = load("fees.json")
    summary = summarize(payload)
    assert summary["product_count"] == len(payload["items"])
    assert summary["max_as_of"]
