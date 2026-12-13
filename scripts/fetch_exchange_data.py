#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch trading/settlement parameters from CFFEX/CZCE/DCE/SHFE/GFEX."""

from __future__ import annotations

import csv
import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
DATA.mkdir(exist_ok=True)
RAW.mkdir(exist_ok=True)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})

# Product metadata (multiplier / tick / name) — exchange standard contract sizes
PRODUCT_META: dict[str, dict[str, Any]] = {
    # CFFEX
    "IF": {"name": "沪深300股指期货", "exchange": "CFFEX", "type": "futures", "multiplier": 300, "tick": 0.2, "unit": "点"},
    "IH": {"name": "上证50股指期货", "exchange": "CFFEX", "type": "futures", "multiplier": 300, "tick": 0.2, "unit": "点"},
    "IC": {"name": "中证500股指期货", "exchange": "CFFEX", "type": "futures", "multiplier": 200, "tick": 0.2, "unit": "点"},
    "IM": {"name": "中证1000股指期货", "exchange": "CFFEX", "type": "futures", "multiplier": 200, "tick": 0.2, "unit": "点"},
    "T": {"name": "10年期国债期货", "exchange": "CFFEX", "type": "futures", "multiplier": 10000, "tick": 0.005, "unit": "百元净价"},
    "TF": {"name": "5年期国债期货", "exchange": "CFFEX", "type": "futures", "multiplier": 10000, "tick": 0.005, "unit": "百元净价"},
    "TS": {"name": "2年期国债期货", "exchange": "CFFEX", "type": "futures", "multiplier": 20000, "tick": 0.002, "unit": "百元净价"},
    "TL": {"name": "30年期国债期货", "exchange": "CFFEX", "type": "futures", "multiplier": 10000, "tick": 0.01, "unit": "百元净价"},
    "IO": {"name": "沪深300股指期权", "exchange": "CFFEX", "type": "options", "multiplier": 100, "tick": 0.2, "unit": "点", "underlying": "IF"},
    "HO": {"name": "上证50股指期权", "exchange": "CFFEX", "type": "options", "multiplier": 100, "tick": 0.2, "unit": "点", "underlying": "IH"},
    "MO": {"name": "中证1000股指期权", "exchange": "CFFEX", "type": "options", "multiplier": 100, "tick": 0.2, "unit": "点", "underlying": "IM"},
    # CZCE (selected)
    "AP": {"name": "苹果", "exchange": "CZCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "CF": {"name": "棉花", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "CJ": {"name": "红枣", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "CY": {"name": "棉纱", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "FG": {"name": "玻璃", "exchange": "CZCE", "type": "futures", "multiplier": 20, "tick": 1, "unit": "元/吨"},
    "MA": {"name": "甲醇", "exchange": "CZCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "OI": {"name": "菜籽油", "exchange": "CZCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "PF": {"name": "短纤", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "PK": {"name": "花生", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "PL": {"name": "丙烯", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 1, "unit": "元/吨"},
    "PR": {"name": "瓶片", "exchange": "CZCE", "type": "futures", "multiplier": 15, "tick": 2, "unit": "元/吨"},
    "PX": {"name": "对二甲苯", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "RM": {"name": "菜籽粕", "exchange": "CZCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "SA": {"name": "纯碱", "exchange": "CZCE", "type": "futures", "multiplier": 20, "tick": 1, "unit": "元/吨"},
    "SF": {"name": "硅铁", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "SH": {"name": "烧碱", "exchange": "CZCE", "type": "futures", "multiplier": 30, "tick": 1, "unit": "元/吨"},
    "SM": {"name": "锰硅", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "SR": {"name": "白糖", "exchange": "CZCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "TA": {"name": "PTA", "exchange": "CZCE", "type": "futures", "multiplier": 5, "tick": 2, "unit": "元/吨"},
    "UR": {"name": "尿素", "exchange": "CZCE", "type": "futures", "multiplier": 20, "tick": 1, "unit": "元/吨"},
    "ZC": {"name": "动力煤", "exchange": "CZCE", "type": "futures", "multiplier": 100, "tick": 0.2, "unit": "元/吨"},
    # DCE
    "a": {"name": "黄大豆1号", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "b": {"name": "黄大豆2号", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "c": {"name": "玉米", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "cs": {"name": "玉米淀粉", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "eb": {"name": "苯乙烯", "exchange": "DCE", "type": "futures", "multiplier": 5, "tick": 1, "unit": "元/吨"},
    "eg": {"name": "乙二醇", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "i": {"name": "铁矿石", "exchange": "DCE", "type": "futures", "multiplier": 100, "tick": 0.5, "unit": "元/吨"},
    "j": {"name": "焦炭", "exchange": "DCE", "type": "futures", "multiplier": 100, "tick": 0.5, "unit": "元/吨"},
    "jd": {"name": "鸡蛋", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/500千克"},
    "jm": {"name": "焦煤", "exchange": "DCE", "type": "futures", "multiplier": 60, "tick": 0.5, "unit": "元/吨"},
    "l": {"name": "聚乙烯", "exchange": "DCE", "type": "futures", "multiplier": 5, "tick": 1, "unit": "元/吨"},
    "lh": {"name": "生猪", "exchange": "DCE", "type": "futures", "multiplier": 16, "tick": 5, "unit": "元/吨"},
    "m": {"name": "豆粕", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "p": {"name": "棕榈油", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 2, "unit": "元/吨"},
    "pg": {"name": "液化石油气", "exchange": "DCE", "type": "futures", "multiplier": 20, "tick": 1, "unit": "元/吨"},
    "pp": {"name": "聚丙烯", "exchange": "DCE", "type": "futures", "multiplier": 5, "tick": 1, "unit": "元/吨"},
    "v": {"name": "聚氯乙烯", "exchange": "DCE", "type": "futures", "multiplier": 5, "tick": 1, "unit": "元/吨"},
    "y": {"name": "豆油", "exchange": "DCE", "type": "futures", "multiplier": 10, "tick": 2, "unit": "元/吨"},
    "lg": {"name": "原木", "exchange": "DCE", "type": "futures", "multiplier": 90, "tick": 0.5, "unit": "元/立方米"},
    # SHFE / INE (INE treated under SHFE group for UI)
    "cu": {"name": "铜", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 10, "unit": "元/吨"},
    "al": {"name": "铝", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "zn": {"name": "锌", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "pb": {"name": "铅", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "ni": {"name": "镍", "exchange": "SHFE", "type": "futures", "multiplier": 1, "tick": 10, "unit": "元/吨"},
    "sn": {"name": "锡", "exchange": "SHFE", "type": "futures", "multiplier": 1, "tick": 10, "unit": "元/吨"},
    "au": {"name": "黄金", "exchange": "SHFE", "type": "futures", "multiplier": 1000, "tick": 0.02, "unit": "元/克"},
    "ag": {"name": "白银", "exchange": "SHFE", "type": "futures", "multiplier": 15, "tick": 1, "unit": "元/千克"},
    "rb": {"name": "螺纹钢", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "hc": {"name": "热轧卷板", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "ss": {"name": "不锈钢", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "bu": {"name": "石油沥青", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "ru": {"name": "天然橡胶", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 5, "unit": "元/吨"},
    "fu": {"name": "燃料油", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "sp": {"name": "纸浆", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 2, "unit": "元/吨"},
    "ao": {"name": "氧化铝", "exchange": "SHFE", "type": "futures", "multiplier": 20, "tick": 1, "unit": "元/吨"},
    "br": {"name": "丁二烯橡胶", "exchange": "SHFE", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "ad": {"name": "铸造铝合金", "exchange": "SHFE", "type": "futures", "multiplier": 10, "tick": 5, "unit": "元/吨"},
    "sc": {"name": "原油", "exchange": "INE", "type": "futures", "multiplier": 1000, "tick": 0.1, "unit": "元/桶"},
    "nr": {"name": "20号胶", "exchange": "INE", "type": "futures", "multiplier": 10, "tick": 5, "unit": "元/吨"},
    "lu": {"name": "低硫燃料油", "exchange": "INE", "type": "futures", "multiplier": 10, "tick": 1, "unit": "元/吨"},
    "bc": {"name": "国际铜", "exchange": "INE", "type": "futures", "multiplier": 5, "tick": 10, "unit": "元/吨"},
    "ec": {"name": "集运指数(欧线)", "exchange": "INE", "type": "futures", "multiplier": 50, "tick": 0.1, "unit": "点"},
    # GFEX
    "si": {"name": "工业硅", "exchange": "GFEX", "type": "futures", "multiplier": 5, "tick": 5, "unit": "元/吨"},
    "lc": {"name": "碳酸锂", "exchange": "GFEX", "type": "futures", "multiplier": 1, "tick": 50, "unit": "元/吨"},
    "ps": {"name": "多晶硅", "exchange": "GFEX", "type": "futures", "multiplier": 3, "tick": 5, "unit": "元/吨"},
    "pt": {"name": "铂", "exchange": "GFEX", "type": "futures", "multiplier": 1000, "tick": 0.05, "unit": "元/克"},
    "pd": {"name": "钯", "exchange": "GFEX", "type": "futures", "multiplier": 1000, "tick": 0.05, "unit": "元/克"},
    "li": {"name": "氢氧化锂", "exchange": "GFEX", "type": "futures", "multiplier": 1, "tick": 50, "unit": "元/吨"},
}

# Broker-published exchange fee baselines (exchange portion), used when official
# download fails (notably DCE anti-bot / SHFE dynamic endpoints). Values are
# exchange standards as of late 2026 broker disclosures, NOT company markups.
BROKER_EXCHANGE_FEES: list[dict[str, Any]] = [
    # DCE — fixed 元/手 or rate; 日内特殊见 notes
    {"code": "a", "fee_open": {"type": "fixed", "value": 2.0}, "fee_close": {"type": "fixed", "value": 2.0}, "fee_close_today": {"type": "fixed", "value": 2.0}, "margin": 0.07, "notes": "交易所标准约2元/手量级；期货公司公示常为8-10元含加收"},
    {"code": "m", "fee_open": {"type": "fixed", "value": 1.5}, "fee_close": {"type": "fixed", "value": 1.5}, "fee_close_today": {"type": "fixed", "value": 1.5}, "margin": 0.07},
    {"code": "y", "fee_open": {"type": "fixed", "value": 2.5}, "fee_close": {"type": "fixed", "value": 2.5}, "fee_close_today": {"type": "fixed", "value": 2.5}, "margin": 0.07},
    {"code": "p", "fee_open": {"type": "fixed", "value": 2.5}, "fee_close": {"type": "fixed", "value": 2.5}, "fee_close_today": {"type": "fixed", "value": 2.5}, "margin": 0.08},
    {"code": "c", "fee_open": {"type": "fixed", "value": 1.2}, "fee_close": {"type": "fixed", "value": 1.2}, "fee_close_today": {"type": "fixed", "value": 1.2}, "margin": 0.07},
    {"code": "cs", "fee_open": {"type": "fixed", "value": 1.5}, "fee_close": {"type": "fixed", "value": 1.5}, "fee_close_today": {"type": "fixed", "value": 1.5}, "margin": 0.06},
    {"code": "i", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "margin": 0.11},
    {"code": "j", "fee_open": {"type": "rate", "value": 0.00014}, "fee_close": {"type": "rate", "value": 0.00014}, "fee_close_today": {"type": "rate", "value": 0.00014}, "margin": 0.12, "notes": "大商所：日内开仓+平今均按平今标准；焦炭日内常高于非日内"},
    {"code": "jm", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "margin": 0.12},
    {"code": "l", "fee_open": {"type": "fixed", "value": 1.0}, "fee_close": {"type": "fixed", "value": 1.0}, "fee_close_today": {"type": "fixed", "value": 1.0}, "margin": 0.07},
    {"code": "v", "fee_open": {"type": "fixed", "value": 1.0}, "fee_close": {"type": "fixed", "value": 1.0}, "fee_close_today": {"type": "fixed", "value": 1.0}, "margin": 0.07},
    {"code": "pp", "fee_open": {"type": "fixed", "value": 1.0}, "fee_close": {"type": "fixed", "value": 1.0}, "fee_close_today": {"type": "fixed", "value": 1.0}, "margin": 0.07},
    {"code": "eg", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 3.0}, "margin": 0.08},
    {"code": "eb", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 3.0}, "margin": 0.07},
    {"code": "pg", "fee_open": {"type": "fixed", "value": 6.0}, "fee_close": {"type": "fixed", "value": 6.0}, "fee_close_today": {"type": "fixed", "value": 6.0}, "margin": 0.08},
    {"code": "lh", "fee_open": {"type": "rate", "value": 0.0002}, "fee_close": {"type": "rate", "value": 0.0002}, "fee_close_today": {"type": "rate", "value": 0.0002}, "margin": 0.08, "notes": "生猪日内手续费显著高于非日内（公司公示常至千分之一量级）"},
    {"code": "jd", "fee_open": {"type": "rate", "value": 0.00015}, "fee_close": {"type": "rate", "value": 0.00015}, "fee_close_today": {"type": "rate", "value": 0.00015}, "margin": 0.08},
    {"code": "lg", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "margin": 0.08},
    # SHFE / INE — 平今折扣用 close_today_discount (1=全收, 0=免收, 2=加倍)
    {"code": "cu", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.0001}, "close_today_discount": 2.0, "margin": 0.09, "notes": "铜平今常为开平标准的约2倍"},
    {"code": "al", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "zn", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "pb", "fee_open": {"type": "fixed", "value": 2.0}, "fee_close": {"type": "fixed", "value": 2.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "ni", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.12},
    {"code": "sn", "fee_open": {"type": "fixed", "value": 3.0}, "fee_close": {"type": "fixed", "value": 3.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.12},
    {"code": "au", "fee_open": {"type": "fixed", "value": 10.0}, "fee_close": {"type": "fixed", "value": 10.0}, "fee_close_today": {"type": "fixed", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08, "notes": "黄金多数时段平今免收；近交割月/特定合约可能提高开平标准"},
    {"code": "ag", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.00005}, "close_today_discount": 1.0, "margin": 0.08},
    {"code": "rb", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "close_today_discount": 1.0, "margin": 0.09},
    {"code": "hc", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "close_today_discount": 1.0, "margin": 0.09},
    {"code": "ss", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08},
    {"code": "bu", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.10},
    {"code": "ru", "fee_open": {"type": "rate", "value": 0.00002}, "fee_close": {"type": "rate", "value": 0.00002}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "fu", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.10},
    {"code": "sp", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08},
    {"code": "ao", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "close_today_discount": 1.0, "margin": 0.09},
    {"code": "br", "fee_open": {"type": "rate", "value": 0.00002}, "fee_close": {"type": "rate", "value": 0.00002}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08},
    {"code": "ad", "fee_open": {"type": "rate", "value": 0.00005}, "fee_close": {"type": "rate", "value": 0.00005}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08},
    {"code": "sc", "fee_open": {"type": "rate", "value": 0.00002}, "fee_close": {"type": "rate", "value": 0.00002}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.10, "notes": "上期能源原油"},
    {"code": "nr", "fee_open": {"type": "rate", "value": 0.00002}, "fee_close": {"type": "rate", "value": 0.00002}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "lu", "fee_open": {"type": "rate", "value": 0.00001}, "fee_close": {"type": "rate", "value": 0.00001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09},
    {"code": "bc", "fee_open": {"type": "rate", "value": 0.00001}, "fee_close": {"type": "rate", "value": 0.00001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.08},
    {"code": "ec", "fee_open": {"type": "fixed", "value": 6.0}, "fee_close": {"type": "fixed", "value": 6.0}, "fee_close_today": {"type": "fixed", "value": 6.0}, "close_today_discount": 1.0, "margin": 0.16},
    # GFEX
    {"code": "si", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.09, "notes": "工业硅平今常免收"},
    {"code": "lc", "fee_open": {"type": "rate", "value": 0.00008}, "fee_close": {"type": "rate", "value": 0.00008}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.12, "notes": "碳酸锂部分合约曾提高至万分之八且平今加倍，需看当日参数"},
    {"code": "ps", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.00025}, "close_today_discount": 2.5, "margin": 0.12, "notes": "多晶硅部分合约平今约万分之12.5"},
    {"code": "pt", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.10},
    {"code": "pd", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0}, "close_today_discount": 0.0, "margin": 0.10},
    {"code": "li", "fee_open": {"type": "rate", "value": 0.0001}, "fee_close": {"type": "rate", "value": 0.0001}, "fee_close_today": {"type": "rate", "value": 0.0001}, "close_today_discount": 1.0, "margin": 0.12},
]


def trading_days_back(n_days: int = 35) -> list[str]:
    days = []
    d = date.today()
    while len(days) < n_days:
        if d.weekday() < 5:
            days.append(d.strftime("%Y%m%d"))
        d -= timedelta(days=1)
    return days


def save_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_number(s: str) -> float | None:
    if s is None:
        return None
    t = str(s).strip().replace(",", "").replace("%", "")
    if t in {"", "-", "—", "N/A", "null"}:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def product_code_from_symbol(symbol: str) -> str:
    m = re.match(r"^([A-Za-z]+)", symbol.strip())
    return m.group(1) if m else symbol


def fee_obj(fee_type: str, value: float | None) -> dict[str, Any]:
    return {"type": fee_type, "value": value}


def parse_cffex_fee(text: str) -> dict[str, Any]:
    text = text.strip()
    if "元/手" in text:
        return fee_obj("fixed", parse_number(text.replace("元/手", "")))
    m = re.search(r"万分之\s*([0-9.]+)", text)
    if m:
        return fee_obj("rate", float(m.group(1)) / 10000.0)
    m = re.search(r"([0-9.]+)\s*%", text)
    if m:
        return fee_obj("rate", float(m.group(1)) / 100.0)
    return fee_obj("unknown", parse_number(text))


def _parse_cffex_text(text: str, d: str, url: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    section = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "期货合约结算业务参数表" in line:
            section = "futures"
            continue
        if "期权合约结算业务参数表" in line:
            section = "options"
            continue
        if line.startswith("期货合约") or line.startswith("合约系列"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if section == "futures" and len(parts) >= 6:
            symbol = parts[0]
            code = product_code_from_symbol(symbol)
            open_fee = parse_cffex_fee(parts[3])
            close_today_rate = parse_number(parts[5].replace("%", ""))
            ct = None
            if open_fee["type"] == "fixed" and close_today_rate is not None:
                ct = fee_obj("fixed", (open_fee["value"] or 0) * close_today_rate / 100.0)
            elif open_fee["type"] == "rate" and close_today_rate is not None:
                ct = fee_obj("rate", (open_fee["value"] or 0) * close_today_rate / 100.0)
            rows.append(
                {
                    "exchange": "CFFEX",
                    "as_of": d,
                    "symbol": symbol,
                    "product_code": code,
                    "instrument_type": "futures",
                    "margin_long": parse_number(parts[1]) / 100.0 if parse_number(parts[1]) else None,
                    "margin_short": parse_number(parts[2]) / 100.0 if parse_number(parts[2]) else None,
                    "fee_open": open_fee,
                    "fee_close": open_fee,
                    "fee_close_today": ct,
                    "close_today_rate_pct": close_today_rate,
                    "delivery_fee_raw": parts[4],
                    "source_urls": [url],
                    "data_quality": "official",
                }
            )
        elif section == "options" and len(parts) >= 6:
            series = parts[0]
            code = product_code_from_symbol(series)
            open_fee = parse_cffex_fee(parts[3])
            close_today_rate = parse_number(parts[5].replace("%", ""))
            ct = None
            if open_fee["type"] == "fixed" and close_today_rate is not None:
                ct = fee_obj("fixed", (open_fee["value"] or 0) * close_today_rate / 100.0)
            rows.append(
                {
                    "exchange": "CFFEX",
                    "as_of": d,
                    "symbol": series,
                    "product_code": code,
                    "instrument_type": "options",
                    "margin_adjust": parse_number(parts[1]) / 100.0 if parse_number(parts[1]) else None,
                    "min_safety": parse_number(parts[2]),
                    "fee_open": open_fee,
                    "fee_close": open_fee,
                    "fee_close_today": ct,
                    "close_today_rate_pct": close_today_rate,
                    "exercise_fee_raw": parts[4],
                    "source_urls": [url],
                    "data_quality": "official",
                }
            )
    return rows


def fetch_cffex(days: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    # Prefer local snapshot if network to cffex is blocked
    for local in [DATA / "cffex_20261123.csv", RAW / "cffex_20261123.csv"]:
        if local.exists() and local.stat().st_size > 500:
            raw = local.read_bytes()
            text = None
            for enc in ("utf-8", "gbk", "gb18030"):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if text and "期货合约" in text:
                parsed = _parse_cffex_text(text, "20261123", str(local))
                print(f"[CFFEX] local {local} -> {len(parsed)}")
                return parsed

    candidates = []
    for d in days[:8]:
        y, m = d[:4], d[4:6]
        candidates.append((d, f"https://www.cffex.com.cn/sj/jscs/{y}{m}/{d[6:]}/{d}_1.csv"))
    candidates.insert(0, ("20261123", "https://www.cffex.com.cn/sj/jscs/202611/23/20261123_1.csv"))

    seen = set()
    for d, url in candidates:
        if url in seen:
            continue
        seen.add(url)
        try:
            r = SESSION.get(url, timeout=20)
            if r.status_code != 200 or "期货合约" not in r.content.decode("gbk", errors="ignore")[:200] and "期货合约" not in r.text:
                # try gbk decode check
                text = r.content.decode("gbk", errors="ignore")
                if "期货合约" not in text:
                    continue
            else:
                text = r.content.decode("gbk", errors="ignore")
            (RAW / f"cffex_{d}.csv").write_text(text, encoding="utf-8")
            parsed = _parse_cffex_text(text, d, url)
            rows.extend(parsed)
            print(f"[CFFEX] ok {d} -> {url} ({len(parsed)})")
            if parsed:
                break
        except Exception as e:
            print(f"[CFFEX] fail {d}: {e}")
    return rows


def fetch_czce(days: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    # Futures: several recent days; options: only newest 2 days (files are huge)
    for idx, d in enumerate(days[:8]):
        y = d[:4]
        fut_url = f"https://www.czce.com.cn/cn/DFSStaticFiles/Future/{y}/{d}/FutureDataClearParams.txt"
        opt_url = f"https://www.czce.com.cn/cn/DFSStaticFiles/Option/{y}/{d}/OptionDataClearParams.txt"
        kinds = [("futures", fut_url)]
        if idx < 2:
            kinds.append(("options", opt_url))
        for kind, url in kinds:
            try:
                r = SESSION.get(url, timeout=25)
                if r.status_code != 200 or len(r.content) < 500:
                    continue
                text = r.content.decode("utf-8", errors="ignore")
                if "结算参数" not in text and "合约代码" not in text:
                    continue
                (RAW / f"czce_{kind}_{d}.txt").write_text(text, encoding="utf-8")
                lines = text.splitlines()
                for line in lines:
                    if "|" not in line or line.strip().startswith("合约代码") or "交易所" in line:
                        continue
                    parts = [p.strip() for p in line.split("|")]
                    if kind == "futures" and len(parts) >= 10:
                        symbol = parts[0]
                        if not re.match(r"^[A-Z]{1,2}\d{3}$", symbol):
                            continue
                        code = product_code_from_symbol(symbol)
                        fee_mode = parts[7]
                        fee_val = parse_number(parts[6])
                        ct_val = parse_number(parts[9])
                        if fee_mode == "绝对值":
                            fo = fee_obj("fixed", fee_val)
                            ct = fee_obj("fixed", ct_val)
                        else:
                            # 比例值：郑商所表内单位为“万分之”
                            fo = fee_obj("rate", (fee_val or 0) / 10000.0)
                            ct = fee_obj("rate", (ct_val or 0) / 10000.0)
                        rows.append(
                            {
                                "exchange": "CZCE",
                                "as_of": d,
                                "symbol": symbol,
                                "product_code": code,
                                "instrument_type": "futures",
                                "settle_price": parse_number(parts[1]),
                                "margin": (parse_number(parts[4]) or 0) / 100.0,
                                "limit_pct": parts[5],
                                "fee_open": fo,
                                "fee_close": fo,
                                "fee_close_today": ct,
                                "fee_mode": fee_mode,
                                "position_limit": parse_number(parts[10]) if len(parts) > 10 else None,
                                "source_urls": [url],
                                "data_quality": "official",
                            }
                        )
                    elif kind == "options" and len(parts) >= 6:
                        symbol = parts[0]
                        if "C" not in symbol and "P" not in symbol:
                            continue
                        code = product_code_from_symbol(symbol)
                        fo = fee_obj("fixed", parse_number(parts[3]))
                        ct = fee_obj("fixed", parse_number(parts[5]))
                        rows.append(
                            {
                                "exchange": "CZCE",
                                "as_of": d,
                                "symbol": symbol,
                                "product_code": code,
                                "instrument_type": "options",
                                "settle_price": parse_number(parts[1]),
                                "option_seller_margin": parse_number(parts[2]),
                                "fee_open": fo,
                                "fee_close": fo,
                                "fee_close_today": ct,
                                "exercise_fee": fee_obj("fixed", parse_number(parts[4])),
                                "source_urls": [url],
                                "data_quality": "official",
                            }
                        )
                print(f"[CZCE] ok {kind} {d}")
            except Exception as e:
                print(f"[CZCE] fail {kind} {d}: {e}")
        # keep a few recent days, stop early once we have one good futures day
        if any(r["as_of"] == d and r["instrument_type"] == "futures" for r in rows):
            # still grab 2-3 days for month coverage later
            pass
        time.sleep(0.2)
    return rows


def fetch_gfex_trade_params() -> list[dict[str, Any]]:
    url = "http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Origin": "http://www.gfex.com.cn",
        "Referer": "http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml",
    }
    rows = []
    try:
        r = SESSION.post(url, data={"trade_type": "0"}, headers=headers, timeout=25)
        r.raise_for_status()
        payload = r.json()
        (RAW / "gfex_day_trade.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        if str(payload.get("code")) != "0":
            print("[GFEX] trade param code != 0")
            return rows
        today = date.today().strftime("%Y%m%d")
        for item in payload.get("data") or []:
            symbol = item.get("contractId") or ""
            if not symbol or "-" in symbol:
                continue
            code = product_code_from_symbol(symbol)
            rows.append(
                {
                    "exchange": "GFEX",
                    "as_of": today,
                    "symbol": symbol,
                    "product_code": code,
                    "instrument_type": "futures",
                    "margin": item.get("specBuyRate"),
                    "hedge_margin": item.get("hedgeBuyRate"),
                    "rise_limit_rate": item.get("riseLimitRate"),
                    "client_buy_limit": item.get("clientBuySerLimit"),
                    "source_urls": [url, "http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml"],
                    "data_quality": "official",
                    "param_kind": "trade",
                }
            )
        # options
        r2 = SESSION.post(url, data={"trade_type": "1"}, headers=headers, timeout=25)
        if r2.ok:
            payload2 = r2.json()
            (RAW / "gfex_day_trade_opt.json").write_text(json.dumps(payload2, ensure_ascii=False), encoding="utf-8")
            for item in payload2.get("data") or []:
                symbol = item.get("contractId") or ""
                if not symbol:
                    continue
                code = product_code_from_symbol(symbol)
                rows.append(
                    {
                        "exchange": "GFEX",
                        "as_of": today,
                        "symbol": symbol,
                        "product_code": code,
                        "instrument_type": "options",
                        "margin": item.get("specBuyRate"),
                        "source_urls": [url, "http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml"],
                        "data_quality": "official",
                        "param_kind": "trade",
                    }
                )
        print(f"[GFEX] trade params {len(rows)}")
    except Exception as e:
        print(f"[GFEX] fail: {e}")
    return rows


def fetch_dce_contract_info() -> list[dict[str, Any]]:
    url = "http://www.dce.com.cn/dcereport/publicweb/tradepara/contractInfo"
    rows = []
    try:
        r = SESSION.post(url, json={"lang": "zh", "tradeType": "1", "varietyId": "all"}, timeout=25)
        if not r.ok:
            print(f"[DCE] contractInfo HTTP {r.status_code}")
            return rows
        payload = r.json()
        (RAW / "dce_contract_info.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        for item in payload.get("data") or []:
            symbol = item.get("contractId") or ""
            code = (item.get("varietyOrder") or product_code_from_symbol(symbol)).lower()
            rows.append(
                {
                    "exchange": "DCE",
                    "symbol": symbol,
                    "product_code": code,
                    "instrument_type": "futures",
                    "multiplier": item.get("unit"),
                    "tick": item.get("tick"),
                    "start": item.get("startTradeDate"),
                    "end": item.get("endTradeDate"),
                    "source_urls": [url, "http://www.dce.com.cn/dce/channel/list/180.html"],
                    "data_quality": "official",
                    "param_kind": "contract_info",
                }
            )
        print(f"[DCE] contract info {len(rows)}")
    except Exception as e:
        print(f"[DCE] fail: {e}")
    return rows


def fetch_shfe_settle_json(days: list[str]) -> list[dict[str, Any]]:
    """Try several known SHFE public JSON endpoints."""
    rows: list[dict[str, Any]] = []
    patterns = [
        "https://www.shfe.com.cn/data/tradedata/future/dailydata/sxsettle{d}.dat",
        "https://www.shfe.com.cn/data/dailydata/settlement{d}.dat",
        "https://www.shfe.com.cn/data/tradedata/future/dailydata/Settle{d}.dat",
    ]
    for d in days[:10]:
        for pat in patterns:
            url = pat.format(d=d)
            try:
                r = SESSION.get(url, timeout=15)
                if r.status_code != 200 or len(r.content) < 200:
                    continue
                text = r.content.decode("utf-8", errors="ignore")
                if text.lstrip().startswith("<"):
                    continue
                (RAW / f"shfe_settle_{d}.dat").write_bytes(r.content)
                # Some endpoints wrap as jsonp
                m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
                if not m:
                    continue
                payload = json.loads(m.group(1))
                cursor = payload.get("o_cursor") or payload.get("data") or []
                if not cursor:
                    continue
                for item in cursor:
                    symbol = item.get("INSTRUMENTID") or item.get("instrumentId") or ""
                    if not symbol:
                        continue
                    code = product_code_from_symbol(symbol).lower()
                    rate = parse_number(str(item.get("TRADEFEERATION") or item.get("tradeFeeRatio") or ""))
                    unit = parse_number(str(item.get("TRADEFEEUNIT") or item.get("tradeFeeUnit") or ""))
                    disc = parse_number(str(item.get("DISCOUNTRATE") or item.get("discountRate") or ""))
                    if unit and unit > 0:
                        fo = fee_obj("fixed", unit)
                    elif rate is not None:
                        # SHFE ratio often in absolute fraction already or ‰ — detect magnitude
                        fo = fee_obj("rate", rate if rate < 0.01 else rate / 1000.0)
                    else:
                        fo = fee_obj("unknown", None)
                    ct = fo
                    if disc is not None and fo["value"] is not None:
                        # DISCOUNTRATE: 0=free close-today, 1=same, >1 surcharge multiple
                        if fo["type"] == "fixed":
                            ct = fee_obj("fixed", fo["value"] * disc)
                        elif fo["type"] == "rate":
                            ct = fee_obj("rate", fo["value"] * disc)
                    rows.append(
                        {
                            "exchange": "SHFE" if not code.startswith(("sc", "nr", "lu", "bc", "ec")) else "INE",
                            "as_of": d,
                            "symbol": symbol,
                            "product_code": code,
                            "instrument_type": "futures",
                            "settle_price": parse_number(str(item.get("SETTLEMENTPRICE") or "")),
                            "margin_long": parse_number(str(item.get("LONGMARGINRATIO") or "")),
                            "margin_short": parse_number(str(item.get("SHORTMARGINRATIO") or "")),
                            "fee_open": fo,
                            "fee_close": fo,
                            "fee_close_today": ct,
                            "close_today_discount": disc,
                            "source_urls": [url, "https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_params=js_f"],
                            "data_quality": "official",
                        }
                    )
                print(f"[SHFE] ok {d} via {url}")
                return rows
            except Exception as e:
                print(f"[SHFE] try fail {url}: {e}")
    return rows


def merge_broker_fees(existing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    have = {(r["exchange"], r["product_code"].lower(), r.get("instrument_type")) for r in existing if r.get("fee_open")}
    extra = []
    sources = [
        "https://www.cjfco.com.cn/main/customerservice/tradingguide/gssxfbzgs/index.shtml",
        "https://appfz.sywgqh.com.cn/Pc/Aboutus/Public_Info/sxfgs",
    ]
    for item in BROKER_EXCHANGE_FEES:
        meta = PRODUCT_META.get(item["code"]) or PRODUCT_META.get(item["code"].upper())
        if not meta:
            continue
        key = (meta["exchange"], item["code"].lower(), meta["type"])
        if key in have:
            continue
        extra.append(
            {
                "exchange": meta["exchange"],
                "as_of": date.today().strftime("%Y%m%d"),
                "symbol": item["code"],
                "product_code": item["code"],
                "instrument_type": meta["type"],
                "margin": item.get("margin"),
                "fee_open": item["fee_open"],
                "fee_close": item["fee_close"],
                "fee_close_today": item["fee_close_today"],
                "close_today_discount": item.get("close_today_discount"),
                "notes": item.get("notes", "交易所官网动态接口未拿到时，用期货公司公示中的交易所口径整理；实际以交易所当日参数为准"),
                "source_urls": sources,
                "data_quality": "broker_proxy",
            }
        )
    return existing + extra


def aggregate_products(fee_rows: list[dict[str, Any]], trade_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prefer latest as_of per exchange+product+type with fee_open
    latest: dict[tuple, dict[str, Any]] = {}
    for r in fee_rows:
        if not r.get("fee_open"):
            continue
        code = r["product_code"]
        key = (r["exchange"], code.upper() if r["exchange"] == "CZCE" else code.lower() if r["exchange"] != "CFFEX" else code.upper(), r.get("instrument_type", "futures"))
        prev = latest.get(key)
        if not prev or str(r.get("as_of", "")) >= str(prev.get("as_of", "")):
            latest[key] = r

    # Attach GFEX margins from trade params
    gfex_margin = {}
    for r in trade_rows:
        if r["exchange"] == "GFEX" and r.get("param_kind") == "trade" and r.get("instrument_type") == "futures":
            gfex_margin[r["product_code"].lower()] = r.get("margin")

    products = []
    for key, r in latest.items():
        exchange, code_key, itype = key
        meta_key = code_key
        meta = PRODUCT_META.get(meta_key) or PRODUCT_META.get(meta_key.lower()) or PRODUCT_META.get(meta_key.upper()) or {}
        code = meta.get("code") or r["product_code"]
        if exchange == "GFEX" and not r.get("margin"):
            r = dict(r)
            r["margin"] = gfex_margin.get(code.lower())
        # representative contract = latest symbol if contract-level, else product code
        products.append(
            {
                "id": f"{exchange}:{code}:{itype}",
                "exchange": exchange,
                "product_code": code,
                "product_name": meta.get("name") or code,
                "instrument_type": itype,
                "multiplier": meta.get("multiplier"),
                "tick_size": meta.get("tick"),
                "quote_unit": meta.get("unit"),
                "as_of": r.get("as_of"),
                "ref_symbol": r.get("symbol"),
                "margin_long": r.get("margin_long") or r.get("margin"),
                "margin_short": r.get("margin_short") or r.get("margin"),
                "fee_open": r.get("fee_open"),
                "fee_close": r.get("fee_close"),
                "fee_close_today": r.get("fee_close_today"),
                "close_today_rate_pct": r.get("close_today_rate_pct"),
                "close_today_discount": r.get("close_today_discount"),
                "exercise_fee": r.get("exercise_fee"),
                "notes": r.get("notes"),
                "data_quality": r.get("data_quality"),
                "source_urls": r.get("source_urls", []),
                "tradable": True,
            }
        )

    # Add options product-level summaries for CZCE from option rows
    opt_by_product: dict[str, dict[str, Any]] = {}
    for r in fee_rows:
        if r.get("instrument_type") != "options" or r.get("exchange") != "CZCE":
            continue
        code = r["product_code"]
        cur = opt_by_product.get(code)
        if not cur or str(r.get("as_of", "")) >= str(cur.get("as_of", "")):
            opt_by_product[code] = r
    for code, r in opt_by_product.items():
        meta = PRODUCT_META.get(code) or {}
        products.append(
            {
                "id": f"CZCE:{code}:options",
                "exchange": "CZCE",
                "product_code": code,
                "product_name": f"{meta.get('name', code)}期权",
                "instrument_type": "options",
                "multiplier": meta.get("multiplier"),
                "tick_size": meta.get("tick"),
                "quote_unit": meta.get("unit"),
                "as_of": r.get("as_of"),
                "ref_symbol": r.get("symbol"),
                "fee_open": r.get("fee_open"),
                "fee_close": r.get("fee_close"),
                "fee_close_today": r.get("fee_close_today"),
                "exercise_fee": r.get("exercise_fee"),
                "data_quality": r.get("data_quality"),
                "source_urls": r.get("source_urls", []),
                "tradable": True,
                "notes": "期权手续费按合约系列汇总；具体行权价合约见原始期权结算参数表",
            }
        )

    products.sort(key=lambda x: (x["exchange"], x["instrument_type"], x["product_code"]))
    return products


def main() -> None:
    days = trading_days_back(40)
    print("days sample", days[:5])

    cffex = fetch_cffex(days)
    czce = fetch_czce(days)
    gfex_trade = fetch_gfex_trade_params()
    dce_info = fetch_dce_contract_info()
    shfe = fetch_shfe_settle_json(days)

    fee_rows = cffex + czce + shfe
    fee_rows = merge_broker_fees(fee_rows)

    # For GFEX, merge broker fees already added; attach margins onto product aggregation
    products = aggregate_products(fee_rows, gfex_trade)

    exchanges = [
        {
            "code": "CFFEX",
            "name": "中国金融期货交易所",
            "site": "https://www.cffex.com.cn/",
            "trade_params": "http://www.cffex.com.cn/cn/jycs.html",
            "settle_params": "http://www.cffex.com.cn/cn/jscs.html",
        },
        {
            "code": "CZCE",
            "name": "郑州商品交易所",
            "site": "https://www.czce.com.cn/",
            "settle_params": "https://www.czce.com.cn/cn/jysj/jscs/H7703030402index_1.htm",
        },
        {
            "code": "DCE",
            "name": "大连商品交易所",
            "site": "http://www.dce.com.cn/",
            "trade_params": "http://www.dce.com.cn/dce/channel/list/180.html",
        },
        {
            "code": "SHFE",
            "name": "上海期货交易所",
            "site": "https://www.shfe.com.cn/",
            "settle_params": "https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_params=js_f",
        },
        {
            "code": "INE",
            "name": "上海国际能源交易中心",
            "site": "https://www.ine.com.cn/",
            "notes": "与上期所同属上海期货交易所体系，网站一并覆盖",
        },
        {
            "code": "GFEX",
            "name": "广州期货交易所",
            "site": "http://www.gfex.com.cn/",
            "trade_params": "http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml",
            "settle_params": "http://www.gfex.com.cn/gfex/rjscs/ywcs.shtml",
        },
    ]

    save_json(DATA / "exchanges.json", exchanges)
    save_json(
        DATA / "fees_raw.json",
        {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "cffex_count": len(cffex),
            "czce_count": len(czce),
            "shfe_count": len(shfe),
            "rows": fee_rows,
        },
    )
    save_json(DATA / "trade_params_raw.json", {"gfex": gfex_trade, "dce_contracts": dce_info})
    save_json(DATA / "instruments.json", products)

    # Compact fees for frontend
    fees = []
    for p in products:
        fees.append(
            {
                "id": p["id"],
                "exchange": p["exchange"],
                "product_code": p["product_code"],
                "product_name": p["product_name"],
                "instrument_type": p["instrument_type"],
                "multiplier": p.get("multiplier"),
                "tick_size": p.get("tick_size"),
                "as_of": p.get("as_of"),
                "margin_long": p.get("margin_long"),
                "margin_short": p.get("margin_short"),
                "fee_open": p.get("fee_open"),
                "fee_close": p.get("fee_close"),
                "fee_close_today": p.get("fee_close_today"),
                "close_today_rate_pct": p.get("close_today_rate_pct"),
                "close_today_discount": p.get("close_today_discount"),
                "exercise_fee": p.get("exercise_fee"),
                "notes": p.get("notes"),
                "data_quality": p.get("data_quality"),
                "source_urls": p.get("source_urls"),
                "tradable": p.get("tradable", True),
            }
        )
    # Keep object shape expected by the frontend / CI (items + generated_on).
    existing_meta: dict[str, Any] = {}
    fees_path = DATA / "fees.json"
    if fees_path.exists():
        try:
            old = json.loads(fees_path.read_text(encoding="utf-8"))
            if isinstance(old, dict):
                for key in ("convention", "close_today_rule_enum"):
                    if key in old:
                        existing_meta[key] = old[key]
        except Exception:
            existing_meta = {}
    save_json(
        fees_path,
        {
            "generated_on": date.today().isoformat(),
            **existing_meta,
            "items": fees,
        },
    )

    # Settlement snapshots summary (recent CZCE days + CFFEX)
    snapshots = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "window_days": 40,
        "cffex_files": sorted([p.name for p in RAW.glob("cffex_*.csv")]),
        "czce_files": sorted([p.name for p in RAW.glob("czce_*.txt")])[:20],
        "notes": "郑商所按日结算参数文件已下载；中金所结算业务参数表CSV已下载；大商所/上期所部分接口受反爬或动态页限制，手续费用官方+期货公司公示交叉补齐。",
    }
    save_json(DATA / "settlement_snapshots.json", snapshots)

    sources_md = f"""# 数据来源与证据链接

生成时间：{datetime.now().isoformat(timespec="seconds")}

## 交易所官网入口

| 交易所 | 官网 | 交易/结算参数 |
| --- | --- | --- |
| 中金所 CFFEX | https://www.cffex.com.cn/ | [交易参数](http://www.cffex.com.cn/cn/jycs.html) / [结算参数](http://www.cffex.com.cn/cn/jscs.html) |
| 郑商所 CZCE | https://www.czce.com.cn/ | 日结算参数 TXT，如 https://www.czce.com.cn/cn/DFSStaticFiles/Future/2026/20261211/FutureDataClearParams.txt |
| 大商所 DCE | http://www.dce.com.cn/ | [日交易参数频道](http://www.dce.com.cn/dce/channel/list/180.html) |
| 上期所 SHFE | https://www.shfe.com.cn/ | [每日结算参数](https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_params=js_f) |
| 广期所 GFEX | http://www.gfex.com.cn/ | [日交易参数](http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml) / [日结算参数](http://www.gfex.com.cn/gfex/rjscs/ywcs.shtml) |

## 手续费交叉校验（期货公司公示）

- 长江期货手续费公示：https://www.cjfco.com.cn/main/customerservice/tradingguide/gssxfbzgs/index.shtml
- 申万期货手续费公示：https://appfz.sywgqh.com.cn/Pc/Aboutus/Public_Info/sxfgs

## 本仓库抓取结果摘要

- CFFEX 原始行数：{len(cffex)}
- CZCE 原始行数：{len(czce)}
- SHFE 原始行数：{len(shfe)}
- 前端可用品种数：{len(products)}
"""
    (DATA / "sources.md").write_text(sources_md, encoding="utf-8")
    print("DONE products", len(products))


if __name__ == "__main__":
    main()
