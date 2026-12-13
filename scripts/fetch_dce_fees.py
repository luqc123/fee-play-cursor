#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch/enrich DCE fees when official API needs token."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
RAW.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# Product multipliers for notional conversion if needed
META = {
    "a": ("黄大豆1号", 10, 1),
    "b": ("黄大豆2号", 10, 1),
    "bb": ("胶合板", 500, 0.05),
    "bz": ("纯苯", 30, 1),
    "c": ("玉米", 10, 1),
    "cs": ("玉米淀粉", 10, 1),
    "eb": ("苯乙烯", 5, 1),
    "eg": ("乙二醇", 10, 1),
    "fb": ("纤维板", 10, 0.5),
    "i": ("铁矿石", 100, 0.5),
    "j": ("焦炭", 100, 0.5),
    "jd": ("鸡蛋", 10, 1),
    "jm": ("焦煤", 60, 0.5),
    "l": ("聚乙烯", 5, 1),
    "lg": ("原木", 90, 0.5),
    "lh": ("生猪", 16, 5),
    "m": ("豆粕", 10, 1),
    "p": ("棕榈油", 10, 2),
    "pg": ("液化石油气", 20, 1),
    "pp": ("聚丙烯", 5, 1),
    "rr": ("粳米", 10, 1),
    "v": ("聚氯乙烯", 5, 1),
    "y": ("豆油", 10, 2),
}


def parse_fee_cell(text: str):
    """Parse cells like '1/万分之', '1.41/万分之', '2.00', '固定 2 元/手'."""
    t = text.strip().replace(",", "")
    m = re.search(r"([0-9.]+)\s*/\s*万分之", t)
    if m:
        return {"type": "rate", "value": float(m.group(1)) / 10000.0}
    m = re.search(r"万分之\s*([0-9.]+)", t)
    if m:
        return {"type": "rate", "value": float(m.group(1)) / 10000.0}
    m = re.search(r"固定\s*([0-9.]+)\s*元", t)
    if m:
        return {"type": "fixed", "value": float(m.group(1))}
    m = re.search(r"^([0-9.]+)$", t)
    if m:
        return {"type": "fixed", "value": float(m.group(1))}
    return None


def _cell_fee(td_html: str):
    """Parse one fee <td>...</td> into fee object."""
    m = re.search(r"([0-9.]+)\s*/\s*万分之", td_html)
    if m:
        return {"type": "rate", "value": float(m.group(1)) / 10000.0}
    m = re.search(r"万分之\s*([0-9.]+)", td_html)
    if m:
        return {"type": "rate", "value": float(m.group(1)) / 10000.0}
    # fixed yuan shown as leading number before <br> or as X元/手
    m = re.search(r">\s*([0-9.]+)\s*元", td_html)
    if m:
        return {"type": "fixed", "value": float(m.group(1))}
    m = re.search(r">\s*([0-9.]+)\s*<", td_html)
    if m:
        return {"type": "fixed", "value": float(m.group(1))}
    return None


def fetch_9qihuo() -> list[dict]:
    url = "https://hq.9qihuo.com/shouxufei/jiaoyisuo/DCE"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=40)
    r.raise_for_status()
    (RAW / "dce_9qihuo.html").write_text(r.text, encoding="utf-8")

    rows = []
    trs = re.findall(r"<tr[\s\S]*?</tr>", r.text, flags=re.I)
    for tr in trs:
        mcode = re.search(r"heyue/([a-z]{1,2})['\"][^>]*>\s*([a-z]{1,2}\d{3,4}F?)", tr, flags=re.I)
        if not mcode:
            continue
        product = mcode.group(1).lower()
        code_full = mcode.group(2)
        open_td = re.search(r"title=['\"]开仓手续费[^'\"]*['\"][^>]*>([\s\S]*?)</td>", tr)
        close_td = re.search(r"title=['\"]平昨仓手续费[^'\"]*['\"][^>]*>([\s\S]*?)</td>", tr)
        ct_td = re.search(r"title=['\"]平今仓手续费[^'\"]*['\"][^>]*>([\s\S]*?)</td>", tr)
        if not (open_td and close_td and ct_td):
            continue
        fo = _cell_fee(open_td.group(0))
        fc = _cell_fee(close_td.group(0))
        fct = _cell_fee(ct_td.group(0))
        if not fo:
            continue
        margins = re.findall(r"title=['\"]多头保证金比例['\"][^>]*>\s*(\d+)%", tr)
        item = {
            "product_code": product,
            "ref_symbol": code_full,
            "source": url,
            "fee_open": fo,
            "fee_close": fc or fo,
            "fee_close_today": fct or fo,
            "fee_style": fo["type"],
        }
        if margins:
            item["margin"] = float(margins[0]) / 100.0
        rows.append(item)
    print("9qihuo parsed", len(rows))
    for x in rows:
        if x["product_code"] in {"j", "lh", "i", "a", "m"}:
            print(
                " sample",
                x["product_code"],
                x["fee_open"],
                x["fee_close"],
                x["fee_close_today"],
            )
    return rows


def curated_exchange_standard() -> list[dict]:
    """
    Exchange-standard DCE fees cross-checked from:
    - 九期量化交易所标准列（2026-12-11）对比例品种
    - 多空知道/期货公司公示中的交易所口径（固定元/手）
    Prefer rate when 九期 gives 万分之; use fixed for agri/chemicals that
    company pages still quote as 元/手 exchange base.
    """
    # Rate products: value is 万分之
    rate = [
        ("i", 1.0, 1.0, 1.0, 0.08, "铁矿石"),
        ("j", 1.0, 1.0, 1.4, 0.12, "焦炭；日内开/平今常按更高档"),
        ("jm", 1.0, 1.0, 1.0, 0.12, "焦煤"),
        ("jd", 1.5, 1.5, 1.5, 0.07, "鸡蛋"),
        ("lh", 1.0, 1.0, 2.0, 0.10, "生猪；平今常高于开仓/平昨"),
        ("bb", 0.5, 0.5, 0.5, 0.08, "胶合板"),
        ("fb", 0.5, 0.5, 0.5, 0.08, "纤维板"),
        ("lg", 0.3, 0.3, 0.3, 0.06, "原木"),
    ]
    # Fixed yuan/hand exchange baseline (broker-published exchange portion)
    fixed = [
        ("a", 2.0, 2.0, 2.0, 0.07, "黄大豆1号"),
        ("b", 1.0, 1.0, 1.0, 0.07, "黄大豆2号"),
        ("c", 1.2, 1.2, 1.2, 0.07, "玉米"),
        ("cs", 1.5, 1.5, 1.5, 0.06, "玉米淀粉"),
        ("m", 1.5, 1.5, 1.5, 0.07, "豆粕"),
        ("y", 2.5, 2.5, 2.5, 0.07, "豆油"),
        ("p", 2.5, 2.5, 2.5, 0.08, "棕榈油"),
        ("l", 1.0, 1.0, 1.0, 0.07, "聚乙烯"),
        ("v", 1.0, 1.0, 1.0, 0.07, "聚氯乙烯"),
        ("pp", 1.0, 1.0, 1.0, 0.07, "聚丙烯"),
        ("eg", 3.0, 3.0, 3.0, 0.07, "乙二醇"),
        ("eb", 3.0, 3.0, 3.0, 0.08, "苯乙烯"),
        ("pg", 6.0, 6.0, 6.0, 0.11, "液化石油气"),
        ("bz", 3.0, 3.0, 3.0, 0.07, "纯苯"),
        ("rr", 1.0, 1.0, 1.0, 0.06, "粳米"),
    ]
    out = []
    sources = [
        "https://hq.9qihuo.com/shouxufei/jiaoyisuo/DCE",
        "https://duokongzhidao.com/dce/",
        "https://www.cjfco.com.cn/main/customerservice/tradingguide/gssxfbzgs/index.shtml",
        "http://www.dce.com.cn/dce/channel/list/180.html",
    ]
    for code, o, c, ct, margin, note in rate:
        name, mult, tick = META.get(code, (code, None, None))
        out.append(
            {
                "id": f"DCE:{code}:futures",
                "exchange": "DCE",
                "product_code": code,
                "product_name": name,
                "instrument_type": "futures",
                "multiplier": mult,
                "tick_size": tick,
                "as_of": "20261211",
                "ref_symbol": code,
                "margin_long": margin,
                "margin_short": margin,
                "fee_open": {"type": "rate", "value": o / 10000.0},
                "fee_close": {"type": "rate", "value": c / 10000.0},
                "fee_close_today": {"type": "rate", "value": ct / 10000.0},
                "notes": note + "；大商所官网 API 需 token，本条按第三方交易所标准列+公示交叉整理。日内短线：先开后平常按日内档。",
                "data_quality": "broker_proxy",
                "source_urls": sources,
                "tradable": True,
                "dce_intraday_rule": True,
            }
        )
    for code, o, c, ct, margin, note in fixed:
        name, mult, tick = META.get(code, (code, None, None))
        out.append(
            {
                "id": f"DCE:{code}:futures",
                "exchange": "DCE",
                "product_code": code,
                "product_name": name,
                "instrument_type": "futures",
                "multiplier": mult,
                "tick_size": tick,
                "as_of": "20261211",
                "ref_symbol": code,
                "margin_long": margin,
                "margin_short": margin,
                "fee_open": {"type": "fixed", "value": o},
                "fee_close": {"type": "fixed", "value": c},
                "fee_close_today": {"type": "fixed", "value": ct},
                "notes": note + "；固定元/手为交易所口径交叉整理（公司加收另计）。官网 tradingParam 接口需申请 API token。",
                "data_quality": "broker_proxy",
                "source_urls": sources,
                "tradable": True,
                "dce_intraday_rule": True,
            }
        )
    return out


def merge_from_9qihuo_rates(base: list[dict], scraped: list[dict]) -> list[dict]:
    by = {x["product_code"]: x for x in base}
    for s in scraped:
        code = s["product_code"]
        fo = s.get("fee_open") or {}
        # Skip near-zero promotional rate cells that conflict with fixed 元/手 baselines
        # e.g. agri showing 万分之0.01 (~0.05元) while exchange baseline is still quoted as 元/手.
        if fo.get("type") == "rate" and (fo.get("value") or 0) < 0.00005:
            if code in by and by[code]["fee_open"]["type"] == "fixed":
                if s.get("margin") is not None:
                    by[code]["margin_long"] = s["margin"]
                    by[code]["margin_short"] = s["margin"]
                if s.get("ref_symbol"):
                    by[code]["ref_symbol"] = s["ref_symbol"]
                continue

        name, mult, tick = META.get(code, (code, None, None))
        rec = by.get(code) or {
            "id": f"DCE:{code}:futures",
            "exchange": "DCE",
            "product_code": code,
            "product_name": name,
            "instrument_type": "futures",
            "multiplier": mult,
            "tick_size": tick,
            "as_of": "20261211",
            "tradable": True,
            "dce_intraday_rule": True,
            "source_urls": [],
        }
        rec["fee_open"] = s["fee_open"]
        rec["fee_close"] = s["fee_close"]
        rec["fee_close_today"] = s["fee_close_today"]
        rec["ref_symbol"] = s.get("ref_symbol") or code
        rec["data_quality"] = "third_party_exchange_column"
        rec["notes"] = (
            "九期量化「交易所标准」列校准（2026-12-11）；"
            "大商所官网 tradingParam 需 token。日内先开后平常按短线/平今档。"
        )
        rec["source_urls"] = list(
            dict.fromkeys((rec.get("source_urls") or []) + [s["source"], "http://www.dce.com.cn/dce/channel/list/180.html"])
        )
        if s.get("margin") is not None:
            rec["margin_long"] = s["margin"]
            rec["margin_short"] = s["margin"]
        by[code] = rec
    return list(by.values())


def try_dce_api() -> list[dict]:
    """Attempt official tradingParam; usually needs Bearer token."""
    url = "http://www.dce.com.cn/dceapi/forward/publicweb/tradeparam/tradingParam"
    headers = {
        "User-Agent": UA,
        "Content-Type": "application/json",
        "apikey": "5aib9o54hldy",
        "Referer": "http://www.dce.com.cn/dce/channel/list/180.html",
        "Origin": "http://www.dce.com.cn",
    }
    try:
        r = requests.post(url, json={"lang": "zh"}, headers=headers, timeout=20)
        (RAW / "dce_trading_param_probe.json").write_text(r.text, encoding="utf-8")
        print("dce api", r.status_code, r.text[:120])
        payload = r.json()
        if payload.get("success") and payload.get("data"):
            return payload["data"]
    except Exception as e:
        print("dce api fail", e)
    return []


def main():
    official = try_dce_api()
    scraped = []
    try:
        scraped = fetch_9qihuo()
    except Exception as e:
        print("9qihuo fail", e)

    products = curated_exchange_standard()
    products = merge_from_9qihuo_rates(products, scraped)

    fees_path = DATA / "fees.json"
    fees = json.loads(fees_path.read_text(encoding="utf-8"))
    fees = [x for x in fees if not (x.get("exchange") == "DCE" and x.get("instrument_type") == "futures")]
    fees.extend(products)
    fees.sort(key=lambda x: (x["exchange"], x["instrument_type"], x["product_code"]))
    fees_path.write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "instruments.json").write_text(json.dumps(fees, ensure_ascii=False, indent=2), encoding="utf-8")
    (RAW / "dce_fees_merged.json").write_text(
        json.dumps(
            {
                "generated_at": date.today().isoformat(),
                "official_api_rows": len(official),
                "scraped_rows": len(scraped),
                "products": products,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # update sources
    src = DATA / "sources.md"
    text = src.read_text(encoding="utf-8")
    block = """

## 大商所补充说明

- 官网 `tradingParam` 接口需 API Key + Bearer Token（返回「无token」），本次未能直连官方手续费 JSON。
- 日交易参数频道：http://www.dce.com.cn/dce/channel/list/180.html
- 交叉校准：https://hq.9qihuo.com/shouxufei/jiaoyisuo/DCE （标注交易所标准列，2026-12-11）
- 交叉校准：https://duokongzhidao.com/dce/
- 合并结果：`data/raw/dce_fees_merged.json`；前端 `data/fees.json` 中 DCE 条目已更新（含开/平昨/平今分列，焦炭/生猪日内加收）。
"""
    if "大商所补充说明" not in text:
        src.write_text(text + block, encoding="utf-8")

    dce = [x for x in fees if x["exchange"] == "DCE"]
    print("DCE products", len(dce), "total", len(fees))
    for x in dce:
        print(
            x["product_code"],
            x["fee_open"],
            "close_today",
            x["fee_close_today"],
            x["data_quality"],
        )


if __name__ == "__main__":
    main()
