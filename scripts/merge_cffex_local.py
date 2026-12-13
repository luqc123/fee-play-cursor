#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse local CFFEX CSV and merge into fees.json / instruments.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

PRODUCT_META = {
    "IF": {"name": "沪深300股指期货", "multiplier": 300, "tick": 0.2, "unit": "点"},
    "IH": {"name": "上证50股指期货", "multiplier": 300, "tick": 0.2, "unit": "点"},
    "IC": {"name": "中证500股指期货", "multiplier": 200, "tick": 0.2, "unit": "点"},
    "IM": {"name": "中证1000股指期货", "multiplier": 200, "tick": 0.2, "unit": "点"},
    "T": {"name": "10年期国债期货", "multiplier": 10000, "tick": 0.005, "unit": "百元净价"},
    "TF": {"name": "5年期国债期货", "multiplier": 10000, "tick": 0.005, "unit": "百元净价"},
    "TS": {"name": "2年期国债期货", "multiplier": 20000, "tick": 0.002, "unit": "百元净价"},
    "TL": {"name": "30年期国债期货", "multiplier": 10000, "tick": 0.01, "unit": "百元净价"},
    "IO": {"name": "沪深300股指期权", "multiplier": 100, "tick": 0.2, "unit": "点"},
    "HO": {"name": "上证50股指期权", "multiplier": 100, "tick": 0.2, "unit": "点"},
    "MO": {"name": "中证1000股指期权", "multiplier": 100, "tick": 0.2, "unit": "点"},
}


def parse_fee(text: str):
    text = text.strip()
    if "元/手" in text:
        return {"type": "fixed", "value": float(text.replace("元/手", "").strip())}
    m = re.search(r"万分之\s*([0-9.]+)", text)
    if m:
        return {"type": "rate", "value": float(m.group(1)) / 10000.0}
    return {"type": "unknown", "value": None}


def product_code(symbol: str) -> str:
    m = re.match(r"^([A-Za-z]+)", symbol.strip())
    return m.group(1) if m else symbol


def parse_csv(path: Path):
    raw = path.read_bytes()
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            text = raw.decode("gbk", errors="ignore")
    section = None
    latest = {}
    for line in text.splitlines():
        line = line.strip()
        if "期货合约结算业务参数表" in line:
            section = "futures"
            continue
        if "期权合约结算业务参数表" in line:
            section = "options"
            continue
        if not line or line.startswith("期货合约") or line.startswith("合约系列"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if section == "futures" and len(parts) >= 6:
            code = product_code(parts[0])
            open_fee = parse_fee(parts[3])
            rate = float(parts[5].replace("%", ""))
            if open_fee["type"] == "fixed":
                ct = {"type": "fixed", "value": open_fee["value"] * rate / 100.0}
            else:
                ct = {"type": "rate", "value": (open_fee["value"] or 0) * rate / 100.0}
            latest[(code, "futures")] = {
                "id": f"CFFEX:{code}:futures",
                "exchange": "CFFEX",
                "product_code": code,
                "product_name": PRODUCT_META.get(code, {}).get("name", code),
                "instrument_type": "futures",
                "multiplier": PRODUCT_META.get(code, {}).get("multiplier"),
                "tick_size": PRODUCT_META.get(code, {}).get("tick"),
                "as_of": "20261123",
                "ref_symbol": parts[0],
                "margin_long": float(parts[1].replace("%", "")) / 100.0,
                "margin_short": float(parts[2].replace("%", "")) / 100.0,
                "fee_open": open_fee,
                "fee_close": open_fee,
                "fee_close_today": ct,
                "close_today_rate_pct": rate,
                "notes": f"平今仓收取率 {rate}%（相对开仓手续费）",
                "data_quality": "official",
                "source_urls": [
                    "http://www.cffex.com.cn/cn/jscs.html",
                    "http://www.cffex.com.cn/sj/jscs/202611/23/20261123_1.csv",
                ],
                "tradable": True,
            }
        elif section == "options" and len(parts) >= 6:
            code = product_code(parts[0])
            open_fee = parse_fee(parts[3])
            rate = float(parts[5].replace("%", ""))
            ct = {"type": "fixed", "value": (open_fee["value"] or 0) * rate / 100.0}
            exercise = parse_fee(parts[4])
            latest[(code, "options")] = {
                "id": f"CFFEX:{code}:options",
                "exchange": "CFFEX",
                "product_code": code,
                "product_name": PRODUCT_META.get(code, {}).get("name", code),
                "instrument_type": "options",
                "multiplier": PRODUCT_META.get(code, {}).get("multiplier"),
                "tick_size": PRODUCT_META.get(code, {}).get("tick"),
                "as_of": "20261123",
                "ref_symbol": parts[0],
                "margin_long": float(parts[1].replace("%", "")) / 100.0,
                "fee_open": open_fee,
                "fee_close": open_fee,
                "fee_close_today": ct,
                "close_today_rate_pct": rate,
                "exercise_fee": exercise,
                "notes": f"平今仓收取率 {rate}%；行权/履约另计",
                "data_quality": "official",
                "source_urls": [
                    "http://www.cffex.com.cn/cn/jscs.html",
                    "http://www.cffex.com.cn/sj/jscs/202611/23/20261123_1.csv",
                ],
                "tradable": True,
            }
    return list(latest.values())


def main():
    preferred = [
        DATA / "cffex_20261127.csv",
        DATA / "cffex_20261123.csv",
        ROOT / "_raw" / "cffex_jscs_20261127.csv",
    ]
    src = next((p for p in preferred if p.exists()), None)
    if not src:
        raise SystemExit("no local CFFEX csv found")
    print("using", src)
    # stamp as_of from filename if possible
    global_as_of = "20261127" if "20261127" in src.name else "20261123"
    cffex = parse_csv(src)
    for row in cffex:
        row["as_of"] = global_as_of
    fees = json.loads((DATA / "fees.json").read_text(encoding="utf-8"))
    fees = [x for x in fees if x.get("exchange") != "CFFEX"] + cffex
    fees.sort(key=lambda x: (x["exchange"], x["instrument_type"], x["product_code"]))
    (DATA / "fees.json").write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "instruments.json").write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")

    # shrink fees_raw to avoid 50MB option dumps in repo working set
    raw_path = DATA / "fees_raw.json"
    if raw_path.exists() and raw_path.stat().st_size > 5_000_000:
        slim = {
            "note": "完整逐合约原始文件见 data/raw/；此文件仅保留摘要以免过大",
            "cffex_merged": len(cffex),
            "frontend_products": len(fees),
        }
        raw_path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")

    sources = (DATA / "sources.md").read_text(encoding="utf-8")
    if "CFFEX 本地CSV" not in sources:
        sources += "\n\n## 中金所补录\n\n- 本地文件 data/cffex_20261123.csv（官网结算业务参数表 20261123）\n"
        (DATA / "sources.md").write_text(sources, encoding="utf-8")
    print("merged CFFEX", len(cffex), "total", len(fees))


if __name__ == "__main__":
    main()
