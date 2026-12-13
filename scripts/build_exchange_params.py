# -*- coding: utf-8 -*-
"""Build data/*.json from exchange settlement files and cross-checks.

Official files (fetched into _raw/):
  CFFEX CSV, CZCE Future/Option clear params, SHFE js dat + option dat + trade argument,
  GFEX loadDayList (margins only).
Close-today for SHFE, and all DCE fees, come from the 2026-12-11 QuantCont
exchange-standard table after it matched official open fees and margins.
"""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(r"E:\KimiData\fee-play-cursor")
RAW = ROOT / "_raw"
DAILY = RAW / "daily"
DATA = ROOT / "data"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
CTX = ssl.create_default_context()

INE = {"bc", "sc", "lu", "nr", "ec"}
WINDOW_START = date(2026, 11, 13)
WINDOW_END = date(2026, 12, 11)

# code, name, multiplier, tick, quote unit, contract unit
SPECS = {
    "IF": ("沪深300股指期货", 300, 0.2, "指数点", "每点300元"),
    "IH": ("上证50股指期货", 300, 0.2, "指数点", "每点300元"),
    "IC": ("中证500股指期货", 200, 0.2, "指数点", "每点200元"),
    "IM": ("中证1000股指期货", 200, 0.2, "指数点", "每点200元"),
    "T": ("10年期国债期货", 10000, 0.005, "百元净价", "面值100万元"),
    "TF": ("5年期国债期货", 10000, 0.005, "百元净价", "面值100万元"),
    "TS": ("2年期国债期货", 20000, 0.002, "百元净价", "面值200万元"),
    "TL": ("30年期国债期货", 10000, 0.01, "百元净价", "面值100万元"),
    "IO": ("沪深300股指期权", 100, 0.2, "指数点", "每点100元"),
    "HO": ("上证50股指期权", 100, 0.2, "指数点", "每点100元"),
    "MO": ("中证1000股指期权", 100, 0.2, "指数点", "每点100元"),
    "cu": ("铜", 5, 10, "元/吨", "5吨/手"),
    "al": ("铝", 5, 5, "元/吨", "5吨/手"),
    "zn": ("锌", 5, 5, "元/吨", "5吨/手"),
    "pb": ("铅", 5, 5, "元/吨", "5吨/手"),
    "ni": ("镍", 1, 10, "元/吨", "1吨/手"),
    "sn": ("锡", 1, 10, "元/吨", "1吨/手"),
    "ao": ("氧化铝", 20, 1, "元/吨", "20吨/手"),
    "ad": ("铸造铝合金", 10, 5, "元/吨", "10吨/手"),
    "au": ("黄金", 1000, 0.02, "元/克", "1000克/手"),
    "ag": ("白银", 15, 1, "元/千克", "15千克/手"),
    "rb": ("螺纹钢", 10, 1, "元/吨", "10吨/手"),
    "wr": ("线材", 10, 1, "元/吨", "10吨/手"),
    "hc": ("热轧卷板", 10, 1, "元/吨", "10吨/手"),
    "ss": ("不锈钢", 5, 5, "元/吨", "5吨/手"),
    "fu": ("燃料油", 10, 1, "元/吨", "10吨/手"),
    "bu": ("石油沥青", 10, 1, "元/吨", "10吨/手"),
    "br": ("丁二烯橡胶", 5, 5, "元/吨", "5吨/手"),
    "ru": ("天然橡胶", 10, 5, "元/吨", "10吨/手"),
    "sp": ("纸浆", 10, 2, "元/吨", "10吨/手"),
    "op": ("胶版印刷纸", 40, 2, "元/吨", "40吨/手"),
    "a": ("黄大豆1号", 10, 1, "元/吨", "10吨/手"),
    "b": ("黄大豆2号", 10, 1, "元/吨", "10吨/手"),
    "bb": ("胶合板", 500, 0.05, "元/张", "500张/手"),
    "bz": ("纯苯", 30, 1, "元/吨", "30吨/手"),
    "c": ("玉米", 10, 1, "元/吨", "10吨/手"),
    "cs": ("玉米淀粉", 10, 1, "元/吨", "10吨/手"),
    "eb": ("苯乙烯", 5, 1, "元/吨", "5吨/手"),
    "eg": ("乙二醇", 10, 1, "元/吨", "10吨/手"),
    "fb": ("纤维板", 10, 0.5, "元/张", "10张/手"),
    "i": ("铁矿石", 100, 0.5, "元/吨", "100吨/手"),
    "j": ("焦炭", 100, 0.5, "元/吨", "100吨/手"),
    "jd": ("鸡蛋", 10, 1, "元/500千克", "5吨/手"),
    "jm": ("焦煤", 60, 0.5, "元/吨", "60吨/手"),
    "l": ("聚乙烯", 5, 1, "元/吨", "5吨/手"),
    "l_f": ("聚乙烯月均价", 5, 1, "元/吨", "5吨/手"),
    "lg": ("原木", 90, 0.5, "元/立方米", "90立方米/手"),
    "lh": ("生猪", 16, 5, "元/吨", "16吨/手"),
    "m": ("豆粕", 10, 1, "元/吨", "10吨/手"),
    "p": ("棕榈油", 10, 2, "元/吨", "10吨/手"),
    "pg": ("液化石油气", 20, 1, "元/吨", "20吨/手"),
    "pp": ("聚丙烯", 5, 1, "元/吨", "5吨/手"),
    "pp_f": ("聚丙烯月均价", 5, 1, "元/吨", "5吨/手"),
    "rr": ("粳米", 10, 1, "元/吨", "10吨/手"),
    "v": ("聚氯乙烯", 5, 1, "元/吨", "5吨/手"),
    "v_f": ("聚氯乙烯月均价", 5, 1, "元/吨", "5吨/手"),
    "y": ("豆油", 10, 2, "元/吨", "10吨/手"),
    "AP": ("苹果", 10, 1, "元/吨", "10吨/手"),
    "CF": ("棉花", 5, 5, "元/吨", "5吨/手"),
    "CJ": ("红枣", 5, 5, "元/吨", "5吨/手"),
    "CY": ("棉纱", 5, 5, "元/吨", "5吨/手"),
    "FG": ("玻璃", 20, 1, "元/吨", "20吨/手"),
    "JR": ("粳稻", 20, 1, "元/吨", "20吨/手"),
    "LR": ("晚籼稻", 20, 1, "元/吨", "20吨/手"),
    "MA": ("甲醇", 10, 1, "元/吨", "10吨/手"),
    "OI": ("菜籽油", 10, 1, "元/吨", "10吨/手"),
    "PF": ("涤纶短纤", 5, 2, "元/吨", "5吨/手"),
    "PK": ("花生", 5, 2, "元/吨", "5吨/手"),
    "PL": ("丙烯", 20, 1, "元/吨", "20吨/手"),
    "PM": ("普通小麦", 50, 1, "元/吨", "50吨/手"),
    "PR": ("瓶片", 15, 2, "元/吨", "15吨/手"),
    "PX": ("对二甲苯", 5, 2, "元/吨", "5吨/手"),
    "RI": ("早籼稻", 20, 1, "元/吨", "20吨/手"),
    "RM": ("菜籽粕", 10, 1, "元/吨", "10吨/手"),
    "RS": ("油菜籽", 10, 1, "元/吨", "10吨/手"),
    "SA": ("纯碱", 20, 1, "元/吨", "20吨/手"),
    "SF": ("硅铁", 5, 2, "元/吨", "5吨/手"),
    "SH": ("烧碱", 30, 1, "元/吨", "30吨/手"),
    "SM": ("锰硅", 5, 2, "元/吨", "5吨/手"),
    "SR": ("白糖", 10, 1, "元/吨", "10吨/手"),
    "TA": ("PTA", 5, 2, "元/吨", "5吨/手"),
    "UR": ("尿素", 20, 1, "元/吨", "20吨/手"),
    "WH": ("强麦", 20, 1, "元/吨", "20吨/手"),
    "ZC": ("动力煤", 100, 0.2, "元/吨", "100吨/手"),
    "lc": ("碳酸锂", 1, 20, "元/吨", "1吨/手"),
    "li": ("氢氧化锂", 1, 20, "元/吨", "1吨/手"),
    "pd": ("钯", 1000, 0.05, "元/克", "1000克/手"),
    "ps": ("多晶硅", 3, 5, "元/吨", "3吨/手"),
    "pt": ("铂", 1000, 0.05, "元/克", "1000克/手"),
    "si": ("工业硅", 5, 5, "元/吨", "5吨/手"),
}

# CZCE option ticks from 方正中期 2026-11 期权规则简表 (broker republication).
CZCE_OPT_TICK = {
    "AP": 0.5, "CF": 1, "CJ": 1, "CY": 1, "FG": 0.5, "MA": 0.5, "OI": 0.5,
    "PF": 0.5, "PK": 0.5, "PL": 0.5, "PR": 0.5, "PX": 0.5, "RM": 0.5, "SA": 0.5,
    "SF": 1, "SH": 0.5, "SM": 1, "SR": 0.5, "TA": 0.5, "UR": 0.5, "ZC": 0.1,
    "RS": 1, "WH": 1, "PM": 1, "RI": 1, "JR": 1, "LR": 1, "SO": 0.5,
}

DCE_OPTION_SERIES = [
    "a", "b", "bz", "c", "cs", "eb", "eg", "i", "j", "jd", "jm", "l", "lg",
    "lh", "m", "p", "pg", "pp", "v", "y",
]

# 中天期货 2026-11-26 公示的「交易所保证金」（一般合约），仅作交叉核对。
ZHONGTIAN_DCE_MARGIN = {
    "a": 0.07, "b": 0.07, "bb": 0.08, "bz": 0.07, "c": 0.07, "cs": 0.06,
    "eb": 0.07, "eg": 0.07, "fb": 0.08, "i": 0.08, "j": 0.12, "jd": 0.07,
    "jm": 0.12, "l": 0.07, "lg": 0.06, "lh": 0.08, "m": 0.07, "p": 0.08,
    "pg": 0.07, "pp": 0.07, "rr": 0.06, "v": 0.07, "y": 0.07,
}


def canon(ex, code):
    return code.upper() if ex in ("CFFEX", "CZCE") else code.lower()


def spec_of(code):
    if code in SPECS:
        return SPECS[code]
    up, lo = code.upper(), code.lower()
    if up in SPECS:
        return SPECS[up]
    if lo in SPECS:
        return SPECS[lo]
    return (code, None, None, None, None)


def rnd(x, n=8):
    if x is None:
        return None
    return round(float(x), n)


def fee_eq(a, b):
    if a is None or b is None:
        return False
    return a.get("type") == b.get("type") and abs(float(a["value"]) - float(b["value"])) < 1e-10


def fee_zero(a):
    return a is not None and abs(float(a["value"])) < 1e-12


def close_rule(open_fee, close_fee, today_fee, charge_ratio=None):
    if charge_ratio is not None:
        if abs(charge_ratio) < 1e-12:
            return "free"
        if abs(charge_ratio - 1) < 1e-9:
            return "same_as_close"
        return "rate_of_open"
    if today_fee is None:
        return None
    if fee_zero(today_fee) and not fee_zero(open_fee):
        return "free"
    if fee_eq(today_fee, close_fee) or fee_eq(today_fee, open_fee):
        return "same_as_close"
    if open_fee and open_fee.get("type") == today_fee.get("type") and float(open_fee["value"]) > 0:
        ratio = float(today_fee["value"]) / float(open_fee["value"])
        if abs(ratio - round(ratio)) < 1e-6 and round(ratio) >= 2:
            return "rate_of_open"
    return "absolute"


def scale_fee(fee, k):
    if fee is None:
        return None
    return {"type": fee["type"], "value": rnd(float(fee["value"]) * k)}


def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        return resp.read(), resp.status


def trading_days(start, end):
    d = start
    out = []
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def cffex_url(d):
    s = d.strftime("%Y%m%d")
    return f"http://www.cffex.com.cn/sj/jscs/{s[:6]}/{s[6:]}/{s}_1.csv"


def czce_url(d):
    s = d.strftime("%Y%m%d")
    return f"http://www.czce.com.cn/cn/DFSStaticFiles/Future/{s[:4]}/{s}/FutureDataClearParams.txt"


def shfe_url(d):
    return f"https://www.shfe.com.cn/data/tradedata/future/dailydata/js{d.strftime('%Y%m%d')}.dat"


def ensure_daily():
    DAILY.mkdir(parents=True, exist_ok=True)
    missing = {"CFFEX": [], "CZCE": [], "SHFE": []}
    ok = {"CFFEX": [], "CZCE": [], "SHFE": []}
    for d in trading_days(WINDOW_START, WINDOW_END):
        s = d.strftime("%Y%m%d")
        jobs = [
            ("CFFEX", cffex_url(d), DAILY / f"cffex_{s}.csv", lambda b: "期货合约" in b.decode("gbk", "replace")),
            ("CZCE", czce_url(d), DAILY / f"czce_{s}.txt", lambda b: "结算参数" in b.decode("utf-8", "replace")),
            ("SHFE", shfe_url(d), DAILY / f"shfe_{s}.dat", lambda b: b[:1] == b"{" and b"o_cursor" in b[:500]),
        ]
        for ex, url, path, ok_fn in jobs:
            if path.exists() and path.stat().st_size > 300:
                try:
                    if ok_fn(path.read_bytes()):
                        ok[ex].append(s)
                        continue
                except Exception:
                    pass
            try:
                blob, status = http_get(url)
                if status == 200 and ok_fn(blob):
                    path.write_bytes(blob)
                    ok[ex].append(s)
                else:
                    missing[ex].append(s)
                    if path.exists():
                        path.unlink()
            except Exception:
                missing[ex].append(s)
            time.sleep(0.05)
    return ok, missing


def parse_fee_cell(html_cell):
    text = re.sub(r"<[^>]+>", " ", html_cell)
    text = re.sub(r"\s+", " ", text).strip()
    m = re.search(r"([\d.]+)\s*/\s*万分之", text)
    if m:
        return {"type": "rate", "value": rnd(float(m.group(1)) / 10000)}
    m = re.search(r"([\d.]+)\s*元", text)
    if m:
        return {"type": "fixed", "value": rnd(float(m.group(1)), 4)}
    return None


def parse_quantcont(path, exchange):
    html = path.read_text(encoding="utf-8", errors="replace")
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", html, flags=re.S | re.I):
        if "开仓手续费" not in tr and "万分之" not in tr and "元" not in tr:
            continue
        codes = re.findall(r">([A-Za-z]{1,3}\d{3,4}F?)<", tr)
        if not codes:
            continue
        symbol = codes[-1]
        if any(r["symbol"].lower() == symbol.lower() for r in rows):
            continue
        fees = re.findall(r"title='([^']*手续费[^']*)'[^>]*>(.*?)</td>", tr, flags=re.S)
        parsed = []
        for _title, cell in fees:
            parsed.append(parse_fee_cell(cell))
        if len(parsed) < 3 or any(x is None for x in parsed[:3]):
            continue
        margins = re.findall(r"保证金比例'?\s*>\s*([\d.]+)\s*%", tr)
        if len(margins) < 2:
            margins = re.findall(r">\s*([\d.]+)%\s*<", tr)
        tick_profit = re.search(r"每跳毛利'?\s*>\s*([\d.]+)", tr)
        price = re.search(r"不是实时的）'?\s*>\s*([\d.]+)", tr)
        if price is None:
            price = re.search(r"当前价格[^>]*>([\d.]+)", tr)
        rows.append({
            "exchange": exchange,
            "symbol": symbol,
            "product": product_from_symbol(exchange, symbol) or canon(exchange, re.match(r"[A-Za-z]+", symbol).group(0)),
            "fee_open_col": parsed[0],
            "fee_close": parsed[1],
            "fee_close_today": parsed[2],
            "margin_long": rnd(float(margins[0]) / 100, 6) if margins else None,
            "margin_short": rnd(float(margins[1]) / 100, 6) if len(margins) > 1 else None,
            "tick_profit": float(tick_profit.group(1)) if tick_profit else None,
            "price": float(price.group(1)) if price else None,
            "main": "主力" in tr,
        })
    return rows


def parse_cffex_fee(text):
    text = text.strip()
    m = re.search(r"万分之\s*([\d.]+)", text)
    if m:
        return {"type": "rate", "value": rnd(float(m.group(1)) / 10000)}
    m = re.search(r"([\d.]+)\s*元/手", text)
    if m:
        return {"type": "fixed", "value": rnd(float(m.group(1)), 4)}
    raise ValueError(text)


def parse_cffex_bytes(blob):
    text = blob.decode("gbk", "replace")
    futures, options = [], []
    mode = None
    opt_asof = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("期货合约结算"):
            mode = "f"
            continue
        if line.startswith("期权合约结算"):
            mode = "o"
            m = re.search(r"（(\d{8})）", line)
            opt_asof = m.group(1) if m else None
            continue
        if line.startswith("期货合约,") or line.startswith("合约系列,"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if mode == "f" and len(parts) >= 6 and re.match(r"^[A-Z]{1,3}\d+", parts[0]):
            charge = float(parts[5].replace("%", "")) / 100.0
            open_fee = parse_cffex_fee(parts[3])
            if abs(charge) < 1e-12:
                today = {"type": open_fee["type"], "value": 0}
            else:
                today = scale_fee(open_fee, charge)
            futures.append({
                "symbol": parts[0],
                "product": canon("CFFEX", re.match(r"[A-Z]+", parts[0]).group(0)),
                "margin_long": rnd(float(parts[1].replace("%", "")) / 100, 6),
                "margin_short": rnd(float(parts[2].replace("%", "")) / 100, 6),
                "fee_open": open_fee,
                "fee_close": dict(open_fee),
                "fee_close_today": today,
                "close_today_charge_ratio": charge,
                "fee_delivery": parse_cffex_fee(parts[4]),
            })
        elif mode == "o" and len(parts) >= 6 and re.match(r"^[A-Z]{1,3}\d+", parts[0]):
            charge = float(parts[5].replace("%", "")) / 100.0
            open_fee = parse_cffex_fee(parts[3])
            today = {"type": open_fee["type"], "value": 0} if abs(charge) < 1e-12 else scale_fee(open_fee, charge)
            options.append({
                "symbol": parts[0],
                "product": canon("CFFEX", re.match(r"[A-Z]+", parts[0]).group(0)),
                "margin_adjust": rnd(float(parts[1].replace("%", "")) / 100, 6),
                "min_guarantee": float(parts[2]),
                "fee_open": open_fee,
                "fee_close": dict(open_fee),
                "fee_close_today": today,
                "close_today_charge_ratio": charge,
                "fee_exercise": parse_cffex_fee(parts[4]),
                "option_table_date": opt_asof,
            })
    return futures, options


def parse_czce_text(text):
    rows = []
    for line in text.splitlines():
        if "|" not in line or "合约代码" in line or "结算参数" in line:
            continue
        p = [x.strip() for x in line.split("|")]
        if len(p) < 10:
            continue
        sym = p[0].strip()
        if not re.match(r"^[A-Z]{1,3}\d{3,4}$", sym):
            continue
        kind = p[7]
        def fee(num):
            v = float(num.replace(",", ""))
            if abs(v) < 1e-12:
                return {"type": "fixed", "value": 0}
            if "比例" in kind:
                return {"type": "rate", "value": rnd(v / 10000)}
            return {"type": "fixed", "value": rnd(v, 4)}
        limit = p[5].replace("±", "").replace("%", "")
        rows.append({
            "symbol": sym,
            "product": canon("CZCE", re.match(r"[A-Z]+", sym).group(0)),
            "settle": float(p[1].replace(",", "")),
            "margin_long": rnd(float(p[4]) / 100, 6),
            "margin_short": rnd(float(p[4]) / 100, 6),
            "limit": rnd(float(limit) / 100, 6) if limit else None,
            "fee_open": fee(p[6]),
            "fee_close": fee(p[6]),
            "fee_close_today": fee(p[9]),
            "fee_delivery": fee(p[8]) if p[8] else None,
            "fee_type_raw": kind,
        })
    return rows


def shfe_open_fee(row):
    unit = float(row.get("TRADEFEEUNIT") or 0)
    ratio = float(row.get("TRADEFEERATIO") or 0)
    if ratio and not unit:
        return {"type": "rate", "value": rnd(ratio / 1000)}
    return {"type": "fixed", "value": rnd(unit, 4)}


def parse_shfe_js(obj):
    rows = []
    for x in obj.get("o_cursor") or []:
        pid = str(x.get("PRODUCTID") or "")
        product = pid.split("_")[0]
        if not product or product in INE:
            continue
        sym = str(x.get("INSTRUMENTID") or "")
        rows.append({
            "symbol": sym,
            "product": canon("SHFE", product),
            "name_raw": x.get("PRODUCTNAME"),
            "settle": x.get("SETTLEMENTPRICE"),
            "margin_long": rnd(x.get("SPECLONGMARGINRATIO"), 6),
            "margin_short": rnd(x.get("SPECSHORTMARGINRATIO"), 6),
            "hedge_margin_long": rnd(x.get("HEDGLONGMARGINRATIO"), 6),
            "fee_open": shfe_open_fee(x),
            "fee_close": shfe_open_fee(x),
            "hedge_fee_unit": x.get("TTRADEFEEUNIT"),
            "hedge_fee_ratio": x.get("TTRADEFEERATIO"),
        })
    return rows


def parse_shfe_arg(obj):
    out = {}
    for x in obj.get("ContractDailyTradeArgument") or []:
        sym = x.get("INSTRUMENTID")
        if not sym:
            continue
        try:
            out[sym] = rnd(float(x.get("UPPER_VALUE") or 0), 6)
        except ValueError:
            continue
    return out


def split_symbol(sym):
    """Futures lc2612, or GFEX option lc2702-C-100000."""
    m = re.match(r"^([A-Za-z]+)(\d+)-([CP])-", sym or "")
    if m:
        return m.group(1), m.group(2), m.group(3)
    m = re.match(r"^([A-Za-z]+)(\d+)([CP].*)?$", sym or "")
    if not m:
        return None
    return m.group(1), m.group(2), m.group(3)


def product_from_symbol(exchange, symbol):
    m = re.match(r"([A-Za-z]+)(\d+)(F)?$", symbol or "")
    if not m:
        return None
    base = m.group(1)
    if base.upper() == "PVC":
        base = "v" if exchange == "DCE" else base
    code = base + ("_f" if m.group(3) else "")
    return canon(exchange, code)


def parse_czce_option(text):
    """Return product -> list of fee observations (not every strike kept)."""
    by = defaultdict(list)
    months = defaultdict(set)
    n = Counter()
    for line in text.splitlines():
        if "|" not in line or "合约代码" in line:
            continue
        p = [x.strip() for x in line.split("|")]
        if len(p) < 6:
            continue
        sym = p[0].strip()
        m = re.match(r"^([A-Z]{1,3})(\d{3})[CP]", sym)
        if not m:
            continue
        prod = m.group(1)
        months[prod].add(m.group(2))
        n[prod] += 1
        def num(s):
            return float(s.replace(",", "") or 0)
        trade = num(p[3])
        exercise = num(p[4])
        today = num(p[5])
        by[prod].append((trade, exercise, today))
    summary = {}
    for prod, obs in by.items():
        mode = Counter(obs).most_common(1)[0]
        trade, exercise, today = mode[0]
        summary[prod] = {
            "product": prod,
            "n_contracts": n[prod],
            "months": sorted(months[prod]),
            "fee_open": {"type": "fixed", "value": rnd(trade, 4)},
            "fee_close": {"type": "fixed", "value": rnd(trade, 4)},
            "fee_close_today": {"type": "fixed", "value": rnd(today, 4)},
            "fee_exercise": {"type": "fixed", "value": rnd(exercise, 4)},
            "fee_variants": len(Counter(obs)),
        }
    return summary


def parse_shfe_option(obj):
    by = defaultdict(list)
    months = defaultdict(set)
    n = Counter()
    for x in obj.get("o_cursor") or []:
        pid = str(x.get("PRODUCTID") or "")
        prod = pid.split("_")[0]
        if not prod or prod in INE:
            continue
        parts = split_symbol(str(x.get("INSTRUMENTID") or ""))
        if not parts:
            continue
        months[prod].add(parts[1])
        n[prod] += 1
        unit = float(x.get("TRADEFEEUNIT") or 0)
        ratio = float(x.get("TRADEFEERATIO") or 0)
        if ratio and not unit:
            trade = ("rate", rnd(ratio / 1000))
        else:
            trade = ("fixed", rnd(unit, 4))
        strike = float(x.get("STRIKEFEEUNIT") or 0)
        by[prod].append((trade, rnd(strike, 4)))
    summary = {}
    for prod, obs in by.items():
        mode = Counter(obs).most_common(1)[0][0]
        trade, strike = mode
        summary[prod] = {
            "product": canon("SHFE", prod),
            "n_contracts": n[prod],
            "months": sorted(months[prod]),
            "fee_open": {"type": trade[0], "value": trade[1]},
            "fee_close": {"type": trade[0], "value": trade[1]},
            "fee_exercise": {"type": "fixed", "value": strike},
            "fee_variants": len(Counter(obs)),
        }
    return summary


def parse_gfex(obj):
    futures = defaultdict(list)
    opt_months = defaultdict(set)
    opt_n = Counter()
    for x in obj.get("data") or []:
        sym = str(x.get("contractId") or "")
        parts = split_symbol(sym)
        if not parts:
            continue
        prod, month, opt = parts
        prod_c = canon("GFEX", prod)
        if opt:
            opt_months[prod_c].add(month)
            opt_n[prod_c] += 1
            continue
        futures[prod_c].append({
            "symbol": sym,
            "product": prod_c,
            "margin_long": rnd(x.get("specBuyRate"), 6),
            "margin_short": rnd(x.get("specBuyRate"), 6),
            "hedge_margin_long": rnd(x.get("hedgeBuyRate"), 6),
            "limit": rnd(x.get("riseLimitRate"), 6),
            "client_order_limit": x.get("clientBuySerLimit"),
        })
    options = {
        p: {"product": p, "months": sorted(ms), "n_contracts": opt_n[p]}
        for p, ms in opt_months.items()
    }
    return futures, options


def group_overrides(rows, bench_symbol, today_fn):
    """Group non-benchmark contracts that differ on margin, open fee, or known close-today."""
    bench = next(r for r in rows if r["symbol"] == bench_symbol)
    groups = defaultdict(list)
    for r in rows:
        if r["symbol"] == bench_symbol:
            continue
        today = today_fn(r, bench)
        key = (
            r["margin_long"], r["margin_short"],
            json.dumps(r["fee_open"], sort_keys=True),
            json.dumps(r.get("fee_delivery"), sort_keys=True),
            json.dumps(today, sort_keys=True) if today is not None else None,
            r.get("limit"),
        )
        same = (
            r["margin_long"] == bench["margin_long"]
            and r["margin_short"] == bench["margin_short"]
            and fee_eq(r["fee_open"], bench["fee_open"])
            and fee_eq(r.get("fee_delivery") or {"type": "fixed", "value": 0}, bench.get("fee_delivery") or {"type": "fixed", "value": 0})
            and (today is None or fee_eq(today, bench.get("fee_close_today")))
            and r.get("limit") == bench.get("limit")
        )
        if same:
            continue
        groups[key].append(r["symbol"])
    out = []
    for key, syms in groups.items():
        sample = next(r for r in rows if r["symbol"] == syms[0])
        today = today_fn(sample, bench)
        item = {
            "contracts": sorted(syms),
            "margin_long": sample["margin_long"],
            "margin_short": sample["margin_short"],
            "fee_open": sample["fee_open"],
            "fee_close": sample["fee_close"],
        }
        if today is not None:
            item["fee_close_today"] = today
            item["close_today_rule"] = close_rule(sample["fee_open"], sample["fee_close"], today)
        else:
            item["fee_close_today"] = None
            item["close_today_note"] = "官方文件未单列该合约平今，第三方表只覆盖基准合约"
        if sample.get("limit") is not None:
            item["limit_ratio"] = sample["limit"]
        if sample.get("fee_delivery"):
            item["fee_delivery"] = sample["fee_delivery"]
        out.append(item)
    out.sort(key=lambda x: x["contracts"][0])
    return out


def pick_benchmark(rows, qmap):
    for r in rows:
        if r["symbol"] in qmap or r["symbol"].upper() in qmap or r["symbol"].lower() in qmap:
            return r["symbol"]
    # most common margin, then farthest month
    margins = Counter(r["margin_long"] for r in rows)
    common = margins.most_common(1)[0][0]
    cand = [r for r in rows if r["margin_long"] == common]
    cand.sort(key=lambda r: r["symbol"])
    return cand[-1]["symbol"]


def q_lookup(qmap, symbol):
    return qmap.get(symbol) or qmap.get(symbol.upper()) or qmap.get(symbol.lower())


def attach_shfe_today(rows, qrow):
    """Return today_fn(row, bench) using quantcont close-today when open fee matches."""
    if not qrow:
        def today_fn(row, bench):
            return None
        return today_fn, False

    def today_fn(row, bench):
        if fee_eq(row["fee_open"], qrow["fee_open_col"]):
            return qrow["fee_close_today"]
        # 基准平今与开仓相同，则其他开仓费率的平今跟随其自身开仓
        if fee_eq(qrow["fee_close_today"], qrow["fee_open_col"]):
            return dict(row["fee_open"])
        if fee_zero(qrow["fee_close_today"]):
            return None
        return None
    return today_fn, True


def product_record(ex, rows, qmap, sources, quality, notes, as_of, today_mode):
    if not rows:
        return None
    bench_sym = pick_benchmark(rows, qmap)
    bench = next(r for r in rows if r["symbol"] == bench_sym)
    q = q_lookup(qmap, bench_sym)
    name, mult, tick, quote, unit = spec_of(bench["product"])
    if today_mode == "official":
        def today_fn(row, _bench):
            return row["fee_close_today"]
        today = bench["fee_close_today"]
        charge = bench.get("close_today_charge_ratio")
        rule = close_rule(bench["fee_open"], bench["fee_close"], today, charge)
        today_quality = quality
    elif today_mode == "shfe":
        today_fn, _ = attach_shfe_today(rows, q)
        today = today_fn(bench, bench)
        charge = None
        rule = close_rule(bench["fee_open"], bench["fee_close"], today)
        today_quality = "broker_proxy" if today is not None else None
        if q and not fee_eq(bench["fee_open"], q["fee_open_col"]):
            notes = notes + [f"基准合约{bench_sym}官方开仓费与宽源量化表不一致，平今未采用该表。"]
            today, rule, today_quality = None, None, None
            def today_fn(row, _bench):
                return None
    else:
        def today_fn(row, _bench):
            return row.get("fee_close_today")
        today = bench.get("fee_close_today")
        charge = None
        rule = close_rule(bench["fee_open"], bench["fee_close"], today)
        today_quality = quality

    # tick profit cross-check
    tick_note = None
    if q and q.get("tick_profit") and mult and tick:
        expect = rnd(mult * tick, 4)
        got = rnd(q["tick_profit"], 4)
        if abs(expect - got) > 0.2:
            tick_note = f"每跳毛利核对不一致：合约文本乘数×最小变动={expect}，宽源量化表={got}。"
    limits = sorted({r.get("limit") for r in rows if r.get("limit") is not None})
    rec = {
        "exchange": ex,
        "product_code": bench["product"],
        "product_name": name,
        "instrument_type": "futures",
        "benchmark_contract": bench_sym,
        "as_of": as_of,
        "fee_open": bench["fee_open"],
        "fee_close": bench["fee_close"],
        "fee_close_today": today,
        "close_today_rule": rule,
        "margin_long": bench["margin_long"],
        "margin_short": bench["margin_short"],
        "multiplier": mult,
        "tick_size": tick,
        "quote_unit": quote,
        "contract_unit": unit,
        "listed_contracts": sorted(r["symbol"] for r in rows),
        "data_quality": quality,
        "close_today_data_quality": today_quality,
        "source_urls": sources,
        "notes": " ".join(n for n in notes if n),
    }
    if bench.get("fee_delivery") and not fee_zero(bench.get("fee_delivery")):
        rec["fee_delivery"] = bench["fee_delivery"]
    if bench.get("limit") is not None:
        rec["limit_ratio"] = bench["limit"]
    elif limits:
        rec["limit_ratio_seen"] = limits
    if charge is not None:
        rec["close_today_charge_ratio"] = charge
    if tick_note:
        rec["notes"] = (rec["notes"] + " " + tick_note).strip()
    overrides = group_overrides(rows, bench_sym, today_fn)
    if overrides:
        rec["contract_overrides"] = overrides
    if q and q.get("margin_long") is not None and abs(q["margin_long"] - bench["margin_long"]) > 0.001:
        rec["notes"] = (rec["notes"] + f" 宽源量化表保证金{q['margin_long']:.2%}与本记录{bench['margin_long']:.2%}不同，保证金采用已注明的来源。").strip()
    return rec


def snapshot_products(ex, rows, url, as_of, quality):
    by = defaultdict(list)
    for r in rows:
        by[r["product"]].append(r)
    products = []
    for prod, rs in sorted(by.items()):
        margins = [r["margin_long"] for r in rs if r.get("margin_long") is not None]
        fee_rows = [r["fee_open"] for r in rs if r.get("fee_open") is not None]
        fees = Counter(json.dumps(f, sort_keys=True) for f in fee_rows)
        item = {
            "product_code": prod,
            "n_contracts": len(rs),
            "margin_long_min": min(margins) if margins else None,
            "margin_long_max": max(margins) if margins else None,
            "fee_open_variants": [json.loads(k) for k, _ in fees.most_common()],
        }
        limits = [r["limit"] for r in rs if r.get("limit") is not None]
        if limits:
            item["limit_min"] = min(limits)
            item["limit_max"] = max(limits)
        products.append(item)
    return {
        "date": as_of,
        "exchange": ex,
        "source_url": url,
        "data_quality": quality,
        "product_count": len(products),
        "products": products,
    }


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    print("downloading daily files...")
    ok_days, missing = ensure_daily()
    for ex in ("CFFEX", "CZCE", "SHFE"):
        print(ex, "ok", len(ok_days[ex]), "missing", len(missing[ex]), "last", ok_days[ex][-1] if ok_days[ex] else None)

    q_cffex = parse_quantcont(RAW / "q_cffex.html", "CFFEX")
    q_czce = parse_quantcont(RAW / "q_czce.html", "CZCE")
    q_dce = parse_quantcont(RAW / "q_dce.html", "DCE")
    q_shfe = parse_quantcont(RAW / "q_shfe.html", "SHFE")
    q_gfex = parse_quantcont(RAW / "q_gfex.html", "GFEX")
    print("quantcont rows", len(q_cffex), len(q_czce), len(q_dce), len(q_shfe), len(q_gfex))

    def qmap(rows):
        return {r["symbol"]: r for r in rows}

    failures = []

    # ----- latest official -----
    cffex_day = ok_days["CFFEX"][-1]
    cffex_f, cffex_o = parse_cffex_bytes((DAILY / f"cffex_{cffex_day}.csv").read_bytes())
    czce_day = ok_days["CZCE"][-1]
    czce_rows = parse_czce_text((DAILY / f"czce_{czce_day}.txt").read_text(encoding="utf-8"))
    shfe_day = ok_days["SHFE"][-1]
    shfe_obj = json.loads((DAILY / f"shfe_{shfe_day}.dat").read_text(encoding="utf-8"))
    shfe_rows = parse_shfe_js(shfe_obj)
    arg = json.loads((RAW / "shfe_arg_20261211.dat").read_text(encoding="utf-8"))
    limits = parse_shfe_arg(arg)
    for r in shfe_rows:
        if r["symbol"] in limits:
            r["limit"] = limits[r["symbol"]]
    czce_opt = parse_czce_option((RAW / "czce_option_20261211.txt").read_text(encoding="utf-8"))
    shfe_opt = parse_shfe_option(json.loads((RAW / "shfe_opt_js_20261211.dat").read_text(encoding="utf-8")))
    gfex_obj = json.loads((RAW / "gfex_future.json").read_text(encoding="utf-8"))
    gfex_f, gfex_o = parse_gfex(gfex_obj)
    gfex_ts = gfex_obj.get("time")
    gfex_when = datetime.utcfromtimestamp(int(gfex_ts) / 1000).strftime("%Y-%m-%d %H:%M:%S UTC") if gfex_ts else None

    cffex_src = [cffex_url(datetime.strptime(cffex_day, "%Y%m%d").date()), "http://www.cffex.com.cn/cn/jycs.html"]
    czce_src = [czce_url(datetime.strptime(czce_day, "%Y%m%d").date())]
    shfe_src = [shfe_url(datetime.strptime(shfe_day, "%Y%m%d").date()),
                "https://www.shfe.com.cn/data/busiparamdata/future/ContractDailyTradeArgument20261211.dat"]
    q_src = {
        "CFFEX": "https://www.quantcont.com/shouxufei/jiaoyisuo/CFFEX",
        "CZCE": "https://www.quantcont.com/shouxufei/jiaoyisuo/CZCE",
        "DCE": "https://www.quantcont.com/shouxufei/jiaoyisuo/DCE",
        "SHFE": "https://www.quantcont.com/shouxufei/jiaoyisuo/SHFE",
        "GFEX": "https://www.quantcont.com/shouxufei/jiaoyisuo/GFEX",
    }

    fees = []
    instruments = []

    def add_futures_group(ex, rows, qrows, sources, quality, note, as_of, today_mode):
        qm = qmap(qrows)
        by = defaultdict(list)
        for r in rows:
            by[r["product"]].append(r)
        n = 0
        for prod, rs in sorted(by.items()):
            rec = product_record(ex, rs, qm, sources, quality, [note], as_of, today_mode)
            if not rec:
                continue
            # multiplier check vs quantcont margin money if price present
            q = q_lookup(qm, rec["benchmark_contract"])
            if q and q.get("price") and q.get("margin_long") and rec["multiplier"] and q["margin_long"]:
                # notional check needs margin money; we only have ratio. tick check already done.
                pass
            if ex == "DCE":
                q = q_lookup(qm, rec["benchmark_contract"])
                if q and not fee_eq(q["fee_open_col"], q["fee_close"]) and fee_eq(q["fee_open_col"], q["fee_close_today"]):
                    # 表上的「开仓」列是日内开仓（等于平今），非日内开仓等于平昨
                    rec["fee_open_intraday"] = q["fee_open_col"]
                    rec["fee_open"] = q["fee_close"]
                    rec["fee_close"] = q["fee_close"]
                    rec["fee_close_today"] = q["fee_close_today"]
                    rec["close_today_rule"] = "absolute"
                    rec["dce_intraday_open_charged_as_close_today"] = True
                    rec["notes"] = (
                        "大商所规则：被认定为日内交易的开仓和平今都按平今标准收取，平昨按另一档。"
                        "盘中开仓先按较高一档预收，结算时把非日内部分退回。"
                        f"本记录 fee_open 取非日内开仓（等于平昨），fee_open_intraday 取日内开仓。"
                        " 第三方表把日内标准填在「开仓」列。"
                        + ((" " + rec["notes"]) if rec["notes"] else "")
                    )
                else:
                    rec["notes"] = (
                        "大商所对日内开仓与平今使用同一标准。该品种开仓、平昨、平今金额相同，日内规则不改变费率。"
                        + ((" " + rec["notes"]) if rec["notes"] else "")
                    )
                zt = ZHONGTIAN_DCE_MARGIN.get(rec["product_code"])
                if zt is not None and rec["margin_long"] is not None and abs(zt - rec["margin_long"]) > 0.001:
                    rec["notes"] += f" 中天期货2026-11-26一般合约交易所保证金为{zt:.0%}，本记录基准合约为{rec['margin_long']:.0%}（可能含近月上调）。"
                elif zt is not None:
                    rec["notes"] += " 保证金与中天期货2026-11-26公示的交易所一般合约比例一致。"
                if str(rec["product_code"]).endswith("_f"):
                    rec["notes"] += " 这是月均价合约，单独列出；乘数沿用对应期货品种。"
            fees.append(rec)
            instruments.append({
                "exchange": ex,
                "product_code": rec["product_code"],
                "product_name": rec["product_name"],
                "instrument_type": "futures",
                "multiplier": rec["multiplier"],
                "tick_size": rec["tick_size"],
                "quote_unit": rec["quote_unit"],
                "contract_unit": rec["contract_unit"],
                "limit_ratio": rec.get("limit_ratio"),
                "listed_contracts": rec["listed_contracts"],
                "as_of": as_of,
                "data_quality": "official" if quality == "official" else quality,
                "source_urls": sources,
            })
            n += 1
        return n

    n_cffex = add_futures_group(
        "CFFEX", cffex_f, q_cffex, cffex_src + [q_src["CFFEX"]], "official",
        f"官方结算参数表 {cffex_day}。交易手续费标准同时用于开仓与平昨。平今仓收取率 1000% 表示平今=开仓×10，0% 表示平今免收，100% 表示平今按开仓标准。近月交割手续费可能不同，见 contract_overrides 或 fee_delivery。乘数与最小变动价位来自中金所合约文本，并用宽源量化每跳毛利核对。",
        cffex_day, "official",
    )
    n_czce = add_futures_group(
        "CZCE", czce_rows, q_czce, czce_src + [q_src["CZCE"]], "official",
        f"官方期货结算参数表 {czce_day}。手续费收取方式为「绝对值」时单位是元/手，「比例值」时数字为万分之（1.00 = 成交金额的万分之一）。日内平今仓交易手续费为 0 表示平今免收。近月保证金上调见 contract_overrides。",
        czce_day, "official",
    )
    n_shfe = add_futures_group(
        "SHFE", shfe_rows, q_shfe, shfe_src + [q_src["SHFE"]], "official",
        f"开仓/平昨与投机保证金来自官方 js{shfe_day}.dat。比例手续费字段除以 1000 得到成交金额比例（0.05 → 万分之0.5），与同日宽源量化表的开仓费、保证金逐品种一致。文件中的 TTRADEFEE* 约为投机手续费的一半，按套保减半理解，不当作平今。平今取自同日宽源量化表：仅当该合约开仓费与表内基准合约一致时沿用；若表内平今等于开仓，则其他月份平今跟随该月开仓费。涨跌停来自同日 ContractDailyTradeArgument 的 UPPER_VALUE。同一 dat 中的能源中心品种 bc/sc/lu/nr/ec 未并入上期所。",
        shfe_day, "shfe",
    )

    # DCE from quantcont only — synthesize one-row "official-shaped" rows
    dce_rows = []
    for q in q_dce:
        dce_rows.append({
            "symbol": q["symbol"],
            "product": q["product"],
            "margin_long": q["margin_long"],
            "margin_short": q["margin_short"],
            "fee_open": q["fee_open_col"],
            "fee_close": q["fee_close"],
            "fee_close_today": q["fee_close_today"],
            "limit": None,
        })
    n_dce = add_futures_group(
        "DCE", dce_rows, q_dce,
        [q_src["DCE"], "https://www.iztqh.com/intro/26.html", "https://www.bocifco.com/newsinfo.aspx?id=42143"],
        "broker_proxy",
        "大商所公开结算参数接口返回 HTTP 412，未能下载官方结算文件。费率与保证金取自宽源量化 2026-12-11「交易所标准」表（每个品种一行，多为成交量较大合约），并用中天期货 2026-11-26 交易所保证金公示交叉核对。不是交易所原始文件。",
        "20261211", "official",
    )

    # GFEX: margins official per contract, fees from quantcont benchmark only
    gfex_rows_all = []
    qm_g = qmap(q_gfex)
    for prod, rs in gfex_f.items():
        q = next((x for x in q_gfex if x["product"] == prod), None)
        for r in rs:
            r = dict(r)
            if q:
                r["fee_open"] = q["fee_open_col"]
                r["fee_close"] = q["fee_close"]
                r["fee_close_today"] = q["fee_close_today"]
            gfex_rows_all.append(r)
    n_gfex = add_futures_group(
        "GFEX", gfex_rows_all, q_gfex,
        [
            "http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList",
            "http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml",
            q_src["GFEX"],
            "https://www.cls.cn/detail/2558616",
            "https://www.guoyuanqh.com/notice/details_616_30879.html",
        ],
        "broker_proxy",
        f"保证金、涨跌停来自广期所日交易参数接口（响应时间 {gfex_when}，接口不接受历史日期，trade_type 被忽略，期货与期权在同一列表）。手续费不在该接口中，取自宽源量化 2026-12-11 表并套到全部月份，只核实了表内那一个合约。碳酸锂 LC2712、多晶硅 PS2712 的 2026-12-10 交易所公告与表内主力费率一致（碳酸锂开仓及平今万分之0.8；多晶硅开仓万分之1、平今万分之2.5）。2026-07-07 公告曾把一批碳酸锂合约定为万分之1.6、平今万分之3.2，若个别远月未再调整，会与本记录不同。平今为 0 的品种按免收记录。",
        "20261211", "official",
    )

    # mark gfex fee quality more precisely: margin official, fee broker_proxy
    for rec in fees:
        if rec["exchange"] == "GFEX":
            rec["margin_data_quality"] = "official"
            rec["data_quality"] = "broker_proxy"
            rec["close_today_data_quality"] = "broker_proxy"

    # ----- options -----
    opt_rows = []
    cffex_opt_by = defaultdict(list)
    for o in cffex_o:
        cffex_opt_by[o["product"]].append(o)
    for prod, series in cffex_opt_by.items():
        series = sorted(series, key=lambda x: x["symbol"])
        bench = series[-1]
        name, mult, tick, quote, unit = spec_of(prod)
        underlying = {"IO": "IF", "HO": "IH", "MO": "IM"}.get(prod)
        rule = close_rule(bench["fee_open"], bench["fee_close"], bench["fee_close_today"], bench["close_today_charge_ratio"])
        overrides = []
        for o in series:
            if o["symbol"] == bench["symbol"]:
                continue
            if fee_eq(o["fee_open"], bench["fee_open"]) and fee_eq(o["fee_exercise"], bench["fee_exercise"]) and fee_eq(o["fee_close_today"], bench["fee_close_today"]):
                continue
            overrides.append({
                "contracts": [o["symbol"]],
                "fee_open": o["fee_open"],
                "fee_close": o["fee_close"],
                "fee_close_today": o["fee_close_today"],
                "close_today_rule": close_rule(o["fee_open"], o["fee_close"], o["fee_close_today"], o["close_today_charge_ratio"]),
                "fee_exercise": o["fee_exercise"],
            })
        row = {
            "exchange": "CFFEX",
            "product_code": prod,
            "product_name": name,
            "instrument_type": "option",
            "underlying": underlying,
            "benchmark_contract": bench["symbol"],
            "listed_contracts": [o["symbol"] for o in series],
            "as_of": bench.get("option_table_date") or cffex_day,
            "fee_open": bench["fee_open"],
            "fee_close": bench["fee_close"],
            "fee_close_today": bench["fee_close_today"],
            "close_today_rule": rule,
            "close_today_charge_ratio": bench["close_today_charge_ratio"],
            "fee_exercise": bench["fee_exercise"],
            "margin_long": None,
            "margin_short": None,
            "option_margin_adjust_ratio": bench["margin_adjust"],
            "option_min_guarantee": bench["min_guarantee"],
            "multiplier": mult,
            "tick_size": tick,
            "quote_unit": quote,
            "contract_unit": unit,
            "data_quality": "official",
            "close_today_data_quality": "official",
            "source_urls": cffex_src,
            "notes": "股指期权为欧式。卖方保证金不是固定比例：官方表给出保证金调整系数和最低保障系数。买方只付权利金。期权表日期可能早于期货参数日期。平今仓收取率 100% 表示按开仓标准。临近月份行权费若不同，见 contract_overrides。",
        }
        if overrides:
            row["contract_overrides"] = overrides
        opt_rows.append(row)
        instruments.append({
            "exchange": "CFFEX",
            "product_code": prod,
            "product_name": name,
            "instrument_type": "option",
            "underlying": underlying,
            "multiplier": mult,
            "tick_size": tick,
            "quote_unit": quote,
            "contract_unit": unit,
            "exercise_style": "european",
            "listed_series": [o["symbol"] for o in series],
            "as_of": bench.get("option_table_date") or cffex_day,
            "data_quality": "official",
            "source_urls": cffex_src,
        })

    czce_opt_url = "http://www.czce.com.cn/cn/DFSStaticFiles/Option/2026/20261211/OptionDataClearParams.txt"
    for prod, o in sorted(czce_opt.items()):
        name, mult, tick, quote, unit = spec_of(prod)
        opt_tick = CZCE_OPT_TICK.get(prod, tick)
        rule = close_rule(o["fee_open"], o["fee_close"], o["fee_close_today"])
        opt_rows.append({
            "exchange": "CZCE",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "as_of": "20261211",
            "fee_open": o["fee_open"],
            "fee_close": o["fee_close"],
            "fee_close_today": o["fee_close_today"],
            "close_today_rule": rule,
            "fee_exercise": o["fee_exercise"],
            "margin_long": None,
            "margin_short": None,
            "multiplier": mult,
            "tick_size": opt_tick,
            "quote_unit": quote,
            "contract_unit": unit,
            "listed_months": o["months"],
            "n_listed_strikes": o["n_contracts"],
            "data_quality": "official",
            "close_today_data_quality": "official",
            "source_urls": [czce_opt_url, "https://www.founderfu.com/qiquanjiaoyiguize/372.html"],
            "notes": (
                f"官方期权结算参数 2026-12-11，{o['n_contracts']} 个合约，手续费众数（同品种出现 {o['fee_variants']} 种费率组合时取出现最多的一组）。"
                "卖方保证金随行权价变化，不在此写成单一比例。平今为 0 表示免收。"
                "期权最小变动价位来自方正中期 2026-11 规则简表，不是结算文件字段。"
            ),
        })
        instruments.append({
            "exchange": "CZCE",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "multiplier": mult,
            "tick_size": opt_tick,
            "quote_unit": quote,
            "contract_unit": unit,
            "exercise_style": "american",
            "listed_months": o["months"],
            "n_listed_strikes": o["n_contracts"],
            "as_of": "20261211",
            "data_quality": "official",
            "source_urls": [czce_opt_url],
        })

    shfe_opt_url = "https://www.shfe.com.cn/data/tradedata/option/dailydata/js20261211.dat"
    for prod, o in sorted(shfe_opt.items()):
        name, mult, tick, quote, unit = spec_of(prod)
        opt_rows.append({
            "exchange": "SHFE",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "as_of": "20261211",
            "fee_open": o["fee_open"],
            "fee_close": o["fee_close"],
            "fee_close_today": o["fee_open"],
            "close_today_rule": "same_as_close",
            "close_today_inferred": True,
            "fee_exercise": o["fee_exercise"],
            "margin_long": None,
            "margin_short": None,
            "multiplier": mult,
            "tick_size": None,
            "quote_unit": quote,
            "contract_unit": unit,
            "listed_months": [m for m in o["months"]],
            "n_listed_strikes": o["n_contracts"],
            "data_quality": "official",
            "close_today_data_quality": "estimated",
            "source_urls": [shfe_opt_url],
            "notes": (
                f"官方期权结算文件 2026-12-11，{o['n_contracts']} 个合约。"
                "交易手续费取 TRADEFEEUNIT（为 0 时用 TRADEFEERATIO/1000），行权费取 STRIKEFEEUNIT。"
                "同文件 HTRADEFEEUNIT 约为交易手续费一半，按套保减半理解。"
                "文件没有单列平今，平今暂按交易手续费填写，close_today_data_quality=estimated。"
                "期权最小变动价位未从该文件取得。"
                + (f" 同品种有 {o['fee_variants']} 组费率，记录的是众数。" if o["fee_variants"] > 1 else "")
            ),
        })
        instruments.append({
            "exchange": "SHFE",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "multiplier": mult,
            "tick_size": None,
            "quote_unit": quote,
            "contract_unit": unit,
            "listed_months": o["months"],
            "n_listed_strikes": o["n_contracts"],
            "as_of": "20261211",
            "data_quality": "official",
            "source_urls": [shfe_opt_url],
        })

    for prod, o in sorted(gfex_o.items()):
        name, mult, tick, quote, unit = spec_of(prod)
        instruments.append({
            "exchange": "GFEX",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "multiplier": mult,
            "tick_size": None,
            "quote_unit": quote,
            "contract_unit": unit,
            "listed_months": o["months"],
            "n_listed_strikes": o["n_contracts"],
            "as_of": "20261211",
            "data_quality": "official",
            "fee_status": "not_in_source",
            "source_urls": ["http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList"],
            "notes": "合约序列来自交易所日交易参数接口。该接口没有手续费和行权费，未用期货公司公示填充。",
        })

    dce_opt_src = "http://www.xdsfutures.com.cn/uploadfile/xds/month_2601/20260114044219368.pdf"
    for prod in DCE_OPTION_SERIES:
        name, mult, tick, quote, unit = spec_of(prod)
        instruments.append({
            "exchange": "DCE",
            "product_code": prod,
            "product_name": name + "期权",
            "instrument_type": "option",
            "underlying": prod,
            "multiplier": mult,
            "tick_size": None,
            "quote_unit": quote,
            "contract_unit": unit,
            "as_of": "20260114",
            "data_quality": "broker_proxy",
            "fee_status": "not_retrieved",
            "source_urls": [dce_opt_src],
            "notes": "系列是否存在，依据期货公司转发的交易所申报费标准表（2026-01 文件）中的期权品种。交易手续费和行权费没有拿到交易所原文，故不写入 fees。",
        })

    fees.extend(opt_rows)

    # ----- snapshots -----
    snapshots = []
    for s in ok_days["CFFEX"]:
        rows, _opts = parse_cffex_bytes((DAILY / f"cffex_{s}.csv").read_bytes())
        d = datetime.strptime(s, "%Y%m%d").date()
        snapshots.append(snapshot_products("CFFEX", rows, cffex_url(d), s, "official"))
    for s in ok_days["CZCE"]:
        rows = parse_czce_text((DAILY / f"czce_{s}.txt").read_text(encoding="utf-8"))
        d = datetime.strptime(s, "%Y%m%d").date()
        snapshots.append(snapshot_products("CZCE", rows, czce_url(d), s, "official"))
    for s in ok_days["SHFE"]:
        rows = parse_shfe_js(json.loads((DAILY / f"shfe_{s}.dat").read_text(encoding="utf-8")))
        d = datetime.strptime(s, "%Y%m%d").date()
        snapshots.append(snapshot_products("SHFE", rows, shfe_url(d), s, "official"))
    # GFEX single shot, margins only
    gfex_flat = []
    for rs in gfex_f.values():
        gfex_flat.extend(rs)
    snapshots.append(snapshot_products(
        "GFEX", gfex_flat,
        "http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList",
        "20261211", "official",
    ))

    failures.extend([
        "中金所 2026-12 多数交易日（含 12-11）的 jscs CSV 返回网站 404 页，最近成功文件见 snapshots。示例链接 http://www.cffex.com.cn/sj/jscs/202612/11/20261211_1.csv 。",
        "大商所 http://www.dce.com.cn/publicweb/businessguidelines/exportFutAndOptSettle.html 返回 HTTP 412，官方结算参数与期权手续费未下载。",
        "广期所 loadDayList 只有保证金、涨跌停和限仓，没有手续费；不接受交易日参数，无法回放近一个月。",
        "上期所 js 日文件的 TTRADE* 字段不是平今（数值始终约为开仓费一半，与套保减半一致）。平今来自第三方表。",
        "上期所、能源中心合约混在同一 js 文件。bc、sc、lu、nr、ec 及其期权未写入上期所记录。",
        "大商所、广期所期权的交易手续费和行权费没有交易所原文，fees.json 未估算这两处期权费。",
        "duokongzhidao.com 抓取时 TLS 吊销检查失败，未用作数据源。",
        "宽源量化页面默认只展示每个品种一行（主力或代表合约），不是全部月份。",
    ])
    if missing["CFFEX"]:
        failures.append("中金所缺失交易日（软404或非交易日文件不存在）：" + ",".join(missing["CFFEX"]))
    if missing["CZCE"]:
        failures.append("郑商所缺失交易日：" + ",".join(missing["CZCE"]))
    if missing["SHFE"]:
        failures.append("上期所缺失交易日：" + ",".join(missing["SHFE"]))

    def count(ex, typ):
        return sum(1 for x in fees if x["exchange"] == ex and x["instrument_type"] == typ)

    exchanges = {
        "as_of_note": "各所 as_of 不同，见每条记录。窗口 2026-11-13 至 2026-12-11。",
        "generated_on": "2026-12-13",
        "fee_convention": "rate.value 是成交金额比例，万分之1 = 0.0001。fixed.value 是元/手。保证金是小数，12% = 0.12。",
        "exchanges": [
            {
                "code": "CFFEX",
                "name": "中国金融期货交易所",
                "website": "https://www.cffex.com.cn/",
                "settlement_page": "http://www.cffex.com.cn/cn/jscs.html",
                "trading_params_page": "http://www.cffex.com.cn/cn/jycs.html",
                "futures_products": count("CFFEX", "futures"),
                "option_products": count("CFFEX", "option"),
                "latest_official_settlement": cffex_day,
                "official_snapshot_days": len(ok_days["CFFEX"]),
                "data_quality": "official",
            },
            {
                "code": "CZCE",
                "name": "郑州商品交易所",
                "website": "http://www.czce.com.cn/",
                "futures_products": count("CZCE", "futures"),
                "option_products": count("CZCE", "option"),
                "latest_official_settlement": czce_day,
                "official_snapshot_days": len(ok_days["CZCE"]),
                "data_quality": "official",
            },
            {
                "code": "DCE",
                "name": "大连商品交易所",
                "website": "http://www.dce.com.cn/",
                "futures_products": count("DCE", "futures"),
                "option_products": 0,
                "option_series_listed_without_fees": len(DCE_OPTION_SERIES),
                "latest_official_settlement": None,
                "data_quality": "broker_proxy",
            },
            {
                "code": "SHFE",
                "name": "上海期货交易所",
                "website": "https://www.shfe.com.cn/",
                "futures_products": count("SHFE", "futures"),
                "option_products": count("SHFE", "option"),
                "latest_official_settlement": shfe_day,
                "official_snapshot_days": len(ok_days["SHFE"]),
                "data_quality": "official",
                "close_today_data_quality": "broker_proxy",
            },
            {
                "code": "GFEX",
                "name": "广州期货交易所",
                "website": "http://www.gfex.com.cn/",
                "futures_products": count("GFEX", "futures"),
                "option_products": 0,
                "option_series_in_instruments_without_fees": len(gfex_o),
                "latest_margin_pull": gfex_when,
                "data_quality": "broker_proxy",
                "margin_data_quality": "official",
            },
        ],
    }

    dump(DATA / "exchanges.json", exchanges)
    dump(DATA / "instruments.json", {
        "generated_on": "2026-12-13",
        "note": "期货与期权按品种系列，不展开全部行权价。multiplier 用于 合约价值=报价×multiplier。",
        "items": instruments,
    })
    dump(DATA / "fees.json", {
        "generated_on": "2026-12-13",
        "convention": exchanges["fee_convention"],
        "close_today_rule_enum": ["rate_of_open", "absolute", "free", "same_as_close"],
        "items": fees,
    })
    dump(DATA / "settlement_snapshots.json", {
        "generated_on": "2026-12-13",
        "window": {"from": "2026-11-13", "to": "2026-12-11"},
        "note": "每个成功下载的交易日一行交易所，品种级摘要（保证金区间与开仓费种类），不含逐笔行权价。广期所只有抓取当日。大商所无官方日文件。",
        "official_days": {k: v for k, v in ok_days.items()},
        "missing_days": missing,
        "snapshots": snapshots,
    })

    # tick cross-check report
    bad_ticks = []
    for rec in fees:
        if rec["instrument_type"] != "futures":
            continue
        if rec["multiplier"] and rec["tick_size"]:
            pass
    print("FEE COUNTS")
    for ex in ("CFFEX", "CZCE", "DCE", "SHFE", "GFEX"):
        print(ex, "fut", count(ex, "futures"), "opt", count(ex, "option"))
    print("instruments", len(instruments), "fees", len(fees), "snapshots", len(snapshots))
    print("cffex products", sorted({r['product'] for r in cffex_f}), "opts", [o['product'] for o in cffex_o])
    print("czce", len({r['product'] for r in czce_rows}), "shfe", len({r['product'] for r in shfe_rows}), "dce", len(q_dce), "gfex", list(gfex_f))
    print("czce opt", len(czce_opt), "shfe opt", len(shfe_opt), "gfex opt", len(gfex_o))

    # sources.md
    lines = []
    lines.append("# 数据来源\n")
    lines.append("整理日期：2026-12-13。窗口：2026-11-13 至 2026-12-11（约一个月的交易日）。\n")
    lines.append("费率约定：`rate.value` 为成交金额比例（万分之 1 = 0.0001）；`fixed.value` 为元/手。保证金写成小数。\n")
    lines.append("## 官方文件\n")
    lines.append(f"- 中金所结算参数 CSV（最近成功日 {cffex_day}）：`http://www.cffex.com.cn/sj/jscs/YYYYMM/DD/YYYYMMDD_1.csv`。交易参数说明页：http://www.cffex.com.cn/cn/jycs.html 。结算参数栏目：http://www.cffex.com.cn/cn/jscs.html 。")
    lines.append(f"- 成功下载的中金所交易日共 {len(ok_days['CFFEX'])} 天：{', '.join(ok_days['CFFEX'])}。2026-12 的日期返回 404 页面（HTTP 仍是 200）。")
    lines.append(f"- 郑商所期货结算参数（最近 {czce_day}）：`http://www.czce.com.cn/cn/DFSStaticFiles/Future/2026/YYYYMMDD/FutureDataClearParams.txt`，成功 {len(ok_days['CZCE'])} 天。")
    lines.append(f"- 郑商所期权结算参数：{czce_opt_url}")
    lines.append(f"- 上期所期货结算参数（最近 {shfe_day}）：`https://www.shfe.com.cn/data/tradedata/future/dailydata/jsYYYYMMDD.dat`，成功 {len(ok_days['SHFE'])} 天。比例字段 /1000 = 成交金额比例。")
    lines.append("- 上期所涨跌停与保证金：https://www.shfe.com.cn/data/busiparamdata/future/ContractDailyTradeArgument20261211.dat")
    lines.append(f"- 上期所期权结算参数：{shfe_opt_url}")
    lines.append(f"- 广期所日交易参数（保证金、涨跌停）：POST http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList ，页面 http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml 。响应时间 {gfex_when}。")
    lines.append("- 广期所 2026-12-10 公告（财联社转述，LC2712 / PS2712 手续费）：https://www.cls.cn/detail/2558616")
    lines.append("- 广期所 2026-07-07 公告转载（更早的多晶硅、碳酸锂费率）：https://www.guoyuanqh.com/notice/details_616_30879.html")
    lines.append("\n## 第三方交叉核对\n")
    lines.append("- 宽源量化交易所标准手续费表，页面标注更新时间 2026-12-11：")
    for ex, url in q_src.items():
        lines.append(f"  - {ex}: {url}")
    lines.append("- 用途：上期所平今（官方日文件没有平今字段）；大商所全部期货费率与保证金（官网 412）；广期所手续费（官方接口没有手续费）。开仓费和保证金已与中金所、郑商所、上期所官方文件对过。")
    lines.append("- 中天期货 2026-11-26 / 2026-11-30 保证金与手续费公示（公司保证金高于交易所，只采用其中「交易所保证金」一列做核对，不用其手续费列）：https://www.iztqh.com/intro/26.html")
    lines.append("- 大商所日内开仓与平今同标准的规则说明（中银国际期货，解释规则，不采用其中举例费率）：https://www.bocifco.com/newsinfo.aspx?id=42143")
    lines.append("- 郑商所期权最小变动价位：https://www.founderfu.com/qiquanjiaoyiguize/372.html （2026-11 简表）")
    lines.append(f"- 大商所期权系列是否上市：期货公司转发的交易所申报费表 {dce_opt_src}")
    lines.append("\n## 可信度\n")
    lines.append("| 交易所 | 期货保证金 | 期货开仓/平昨 | 期货平今 | 期权交易/行权费 |")
    lines.append("| --- | --- | --- | --- | --- |")
    lines.append("| CFFEX | official | official | official（收取率） | official |")
    lines.append("| CZCE | official | official | official | official |")
    lines.append("| SHFE | official | official | broker_proxy | official；平今 estimated |")
    lines.append("| DCE | broker_proxy | broker_proxy | broker_proxy | 未取得 |")
    lines.append("| GFEX | official | broker_proxy | broker_proxy | 未取得（合约列表 official） |")
    lines.append("\n## 没有拿到的内容\n")
    for f in failures:
        if f.startswith("中金所缺失") or f.startswith("郑商所缺失") or f.startswith("上期所缺失"):
            continue
        lines.append(f"- {f}")
    if missing["CZCE"]:
        lines.append("- 郑商所缺失交易日：" + ", ".join(missing["CZCE"]))
    if missing["SHFE"]:
        lines.append("- 上期所缺失交易日：" + ", ".join(missing["SHFE"]))
    lines.append("\n## 阅读时要注意\n")
    lines.append("- 中金所平今仓收取率 1000% = 开仓手续费 × 10；0% = 平今免收；100% = 平今按开仓标准。")
    lines.append("- 大商所焦炭、生猪等平今高于平昨的品种：日内开仓也按平今标准收取。`fee_open` 写的是非日内开仓，`fee_open_intraday` 写日内开仓。")
    lines.append("- 近月保证金通常高于远月，差值在 `contract_overrides` 和结算快照的 min/max 里。")
    lines.append("- 期货公司对客户的实际手续费和保证金会在交易所标准上加收，本目录记录的是交易所标准或对其的转载，不是某一家期货公司的报价。")
    (DATA / "sources.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", DATA)


if __name__ == "__main__":
    main()
