#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge official SHFE/INE settlement JSON from _raw into fees.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = ROOT / "_raw"

META = {
    "cu": ("铜", 5, 10),
    "al": ("铝", 5, 5),
    "zn": ("锌", 5, 5),
    "pb": ("铅", 5, 5),
    "ni": ("镍", 1, 10),
    "sn": ("锡", 1, 10),
    "au": ("黄金", 1000, 0.02),
    "ag": ("白银", 15, 1),
    "rb": ("螺纹钢", 10, 1),
    "hc": ("热轧卷板", 10, 1),
    "ss": ("不锈钢", 5, 5),
    "bu": ("石油沥青", 10, 1),
    "ru": ("天然橡胶", 10, 5),
    "fu": ("燃料油", 10, 1),
    "sp": ("纸浆", 10, 2),
    "ao": ("氧化铝", 20, 1),
    "br": ("丁二烯橡胶", 5, 5),
    "ad": ("铸造铝合金", 10, 5),
    "sc": ("原油", 1000, 0.1),
    "nr": ("20号胶", 10, 5),
    "lu": ("低硫燃料油", 10, 1),
    "bc": ("国际铜", 5, 10),
    "ec": ("集运指数(欧线)", 50, 0.1),
}

INE = {"sc", "nr", "lu", "bc", "ec"}


def product_of(symbol: str) -> str:
    m = re.match(r"^([a-zA-Z]+)", symbol)
    return (m.group(1) if m else symbol).lower()


def main():
    path = RAW / "shfe_js_20261211.dat"
    payload = json.loads(path.read_text(encoding="utf-8"))
    latest = {}
    for item in payload.get("o_cursor") or []:
        symbol = item.get("INSTRUMENTID") or ""
        code = product_of(symbol)
        # keep near-month-ish first seen / last overwrite — prefer non-delivery if possible
        unit = float(item.get("TRADEFEEUNIT") or 0)
        tunit = float(item.get("TTRADEFEEUNIT") or 0)
        ratio = float(item.get("TRADEFEERATIO") or 0)
        tratio = float(item.get("TTRADEFEERATIO") or 0)
        # SHFE JSON ratio unit is ‰ (per thousand of notional)
        if unit > 0:
            fo = {"type": "fixed", "value": unit}
            ct = {"type": "fixed", "value": tunit}
        else:
            fo = {"type": "rate", "value": ratio / 1000.0}
            ct = {"type": "rate", "value": tratio / 1000.0}
        exchange = "INE" if code in INE else "SHFE"
        name, mult, tick = META.get(code, (item.get("PRODUCTNAME") or code, None, None))
        latest[code] = {
            "id": f"{exchange}:{code}:futures",
            "exchange": exchange,
            "product_code": code,
            "product_name": name,
            "instrument_type": "futures",
            "multiplier": mult,
            "tick_size": tick,
            "as_of": "20261211",
            "ref_symbol": symbol,
            "margin_long": item.get("SPECLONGMARGINRATIO"),
            "margin_short": item.get("SPECSHORTMARGINRATIO"),
            "fee_open": fo,
            "fee_close": fo,
            "fee_close_today": ct,
            "notes": "上期所/能源中心官方结算参数 JSON；比例字段按千分之(‰)换算",
            "data_quality": "official",
            "source_urls": [
                "https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_params=js_f",
                str(path).replace("\\", "/"),
            ],
            "tradable": True,
        }

    fees = json.loads((DATA / "fees.json").read_text(encoding="utf-8"))
    fees = [x for x in fees if not (x.get("exchange") in {"SHFE", "INE"} and x.get("instrument_type") == "futures")]
    fees.extend(latest.values())
    fees.sort(key=lambda x: (x["exchange"], x["instrument_type"], x["product_code"]))
    (DATA / "fees.json").write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "instruments.json").write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")
    # also copy raw into data/raw
    (DATA / "raw").mkdir(exist_ok=True)
    (DATA / "raw" / "shfe_js_20261211.dat").write_bytes(path.read_bytes())
    print("SHFE/INE products", len(latest), "total", len(fees))
    for c in ["cu", "au", "rb", "sc"]:
        print(c, latest.get(c, {}).get("fee_open"), latest.get(c, {}).get("fee_close_today"))


if __name__ == "__main__":
    main()
