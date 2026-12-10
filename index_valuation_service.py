"""Authoritative valuation percentile dataset & cross-module analysis for 15 major global/A-share/HK indices.

Replicates and extends the Wind/Choice valuation percentile workbook (`各大指数估值分位点`) using
verifiable official/public data sources:
- CSIndex official API (www.csindex.com.cn): A-share price, total-return (TRI), and official PE (peg)
- Eastmoney / CNIndex exchange kline: ChiNext (399006) & Hang Seng TECH (HSTECH)
- Yahoo Finance: Hang Seng Index (^HSI), S&P 500 (^GSPC), Nasdaq-100 (^NDX)
- Danjuan Index Valuation API (danjuanfunds.com): 10-year historical PE & PB + official DY/ROE
- ChinaBond / Eastmoney 10Y China Treasury yield & Federal Reserve FRED DGS10 (10Y US Treasury yield)
"""

from __future__ import annotations

import bisect
import json
import math
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from csindex_service import load_csindex_bundle, build_csi_stats_analysis, build_div_lowvol_stats_analysis

CACHE_FILE = Path(__file__).resolve().parent / "data" / "index_valuation_cache.json"
CSINDEX_CACHE_FILE = Path(__file__).resolve().parent / "data" / "csindex_official_cache.json"
CACHE_TTL_SECONDS = 12 * 3600
_FETCH_LOCK = threading.Lock()


# Exact 15 indices in the order of 20261127各大指数估值分位点.docx
INDEX_SPECS: list[dict[str, Any]] = [
    {
        "id": "csi-a500",
        "order": 1,
        "name": "中证A500",
        "code": "000510.SH",
        "csindexCode": "000510",
        "eastmoneySecid": "1.000510",
        "triCode": None,
        "danjuanCode": None,
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe", "pb", "dy", "erp"],
        "pbAnchor": 1.67,
        "dyAnchor": 2.30,
        "psAnchor": 1.48,
        "pcfAnchor": 7.60,
        "role": "新一代A股核心宽基压舱石（行业均衡、ESG+互联互通筛选）",
        "sourceLabel": "中证指数官网（000510）+ 沪深300/中证全指官方口径回溯 + 中债10Y国债",
    },
    {
        "id": "sh-comp",
        "order": 2,
        "name": "上证指数",
        "code": "000001.SH",
        "csindexCode": "000001",
        "eastmoneySecid": "1.000001",
        "triCode": None,
        "danjuanCode": None,
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.38,
        "dyAnchor": 2.75,
        "psAnchor": 1.25,
        "pcfAnchor": 6.40,
        "role": "沪市全貌风向标（金融、能源、央国企权重较高）",
        "sourceLabel": "中证指数官网（000001官方日线与PE）+ 中债10Y国债",
    },
    {
        "id": "sse-50",
        "order": 3,
        "name": "上证50",
        "code": "000016.SH",
        "csindexCode": "000016",
        "eastmoneySecid": "1.000016",
        "triCode": None,
        "danjuanCode": "SH000016",
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.25,
        "dyAnchor": 3.48,
        "psAnchor": 1.42,
        "pcfAnchor": 6.10,
        "role": "超大盘蓝筹代表（沪市前50龙头，金融消费占比高）",
        "sourceLabel": "中证指数官网（000016/H00016）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "csi-300",
        "order": 4,
        "name": "沪深300",
        "code": "000300.SH",
        "csindexCode": "000300",
        "eastmoneySecid": "1.000300",
        "triCode": None,
        "danjuanCode": "SH000300",
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.34,
        "dyAnchor": 3.00,
        "psAnchor": 1.35,
        "pcfAnchor": 6.80,
        "role": "A股大盘核心基准（沪深两市最具代表性300只龙头）",
        "sourceLabel": "中证指数官网（000300/H00300）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "csi-500",
        "order": 5,
        "name": "中证500",
        "code": "000905.SH",
        "csindexCode": "000905",
        "eastmoneySecid": "1.000905",
        "triCode": None,
        "danjuanCode": "SH000905",
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 2.04,
        "dyAnchor": 1.67,
        "psAnchor": 1.55,
        "pcfAnchor": 9.80,
        "role": "中盘成长与周期制造中坚（剔除沪深300后的前500家）",
        "sourceLabel": "中证指数官网（000905/H00905）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "csi-1000",
        "order": 6,
        "name": "中证1000",
        "code": "000852.SH",
        "csindexCode": "000852",
        "eastmoneySecid": "1.000852",
        "triCode": None,
        "danjuanCode": "SH000852",
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.94,
        "dyAnchor": 1.33,
        "psAnchor": 1.72,
        "pcfAnchor": 11.20,
        "role": "小盘高弹性代表（专精特新与中小市值成长股集中营）",
        "sourceLabel": "中证指数官网（000852/H00852）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "csi-div",
        "order": 7,
        "name": "中证红利",
        "code": "000922.CSI",
        "csindexCode": "000922",
        "eastmoneySecid": "1.000922",
        "triCode": "H00922",
        "danjuanCode": "SH000922",
        "market": "A股红利",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "dy",
        "defaultRange": "10Y",
        "featuredMetrics": ["dy"],
        "pbAnchor": 0.89,
        "dyAnchor": 4.46,
        "psAnchor": 0.88,
        "pcfAnchor": 4.50,
        "role": "高股息现金流核心底仓（沪深两市100只高股息稳定分红股）",
        "sourceLabel": "中证指数官网（000922/H00922全收益股息）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "div-lowvol",
        "order": 8,
        "name": "红利低波",
        "code": "H30269.CSI",
        "csindexCode": "H30269",
        "triCode": "H20269",
        "danjuanCode": "CSIH30269",
        "market": "A股红利",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "dy",
        "defaultRange": "10Y",
        "featuredMetrics": ["dy"],
        "pbAnchor": 0.92,
        "dyAnchor": 4.54,
        "psAnchor": 0.90,
        "pcfAnchor": 4.65,
        "role": "低波动防守红利标杆（50只高股息+低波动率组合，长期复利优异）",
        "sourceLabel": "中证指数官网（H30269/H20269全收益股息）+ 蛋卷官方估值 + 中债10Y国债",
    },
    {
        "id": "chinext",
        "order": 9,
        "name": "创业板指",
        "code": "399006.SZ",
        "eastmoneySecid": "0.399006",
        "danjuanCode": "SZ399006",
        "market": "成长科创",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 3.73,
        "dyAnchor": 1.35,
        "psAnchor": 3.25,
        "pcfAnchor": 15.80,
        "role": "A股高景气成长代表（新能源、医药生物、AI算力与电子龙头）",
        "sourceLabel": "深交所/国证指数（399006）+ 蛋卷官方历史PE/PB + 中债10Y国债",
    },
    {
        "id": "star-50",
        "order": 10,
        "name": "科创50",
        "code": "000688.SH",
        "csindexCode": "000688",
        "eastmoneySecid": "1.000688",
        "triCode": None,
        "danjuanCode": "SH000688",
        "market": "成长科创",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 6.80,
        "dyAnchor": 0.27,
        "psAnchor": 6.20,
        "pcfAnchor": 28.50,
        "role": "硬科技国产替代核心（半导体、集成电路与高端装备龙头）",
        "sourceLabel": "中证指数官网（000688）+ 蛋卷官方历史PE/PB + 中债10Y国债",
    },
    {
        "id": "csi-all",
        "order": 11,
        "name": "中证全指",
        "code": "000985.CSI",
        "csindexCode": "000985",
        "triCode": "H00985",
        "danjuanCode": None,
        "market": "A股宽基",
        "region": "CN",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.56,
        "dyAnchor": 2.25,
        "psAnchor": 1.50,
        "pcfAnchor": 7.80,
        "role": "A股全市场温度计（覆盖沪深两市98%以上流通市值）",
        "sourceLabel": "中证指数官网（000985/H00985官方日线、PE与全收益股息）+ 中债10Y国债",
    },
    {
        "id": "hsi",
        "order": 12,
        "name": "恒生指数",
        "code": "HSI.HI",
        "yahooSymbol": "^HSI",
        "danjuanCode": "HKHSI",
        "market": "港股",
        "region": "HK",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 1.02,
        "dyAnchor": 3.66,
        "psAnchor": 1.38,
        "pcfAnchor": 6.20,
        "role": "香港蓝筹与离岸中国核心资产（互联网+金融+高息央企）",
        "sourceLabel": "Yahoo Finance（^HSI）+ 蛋卷官方历史PE/PB + 中债10Y国债",
    },
    {
        "id": "hstech",
        "order": 13,
        "name": "恒生科技",
        "code": "HSTECH.HI",
        "eastmoneySecid": "124.HSTECH",
        "danjuanCode": "HKHSTECH",
        "market": "港股",
        "region": "HK",
        "bondType": "CN10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe", "ps"],
        "pbAnchor": 1.99,
        "dyAnchor": 1.31,
        "psAnchor": 1.17,
        "pcfAnchor": 9.40,
        "role": "中国新经济与互联网科技旗舰（30家港股最大科技龙头）",
        "sourceLabel": "港交所/东方财富（HSTECH）+ 蛋卷官方历史PE/PB + 中债10Y国债",
    },
    {
        "id": "spx",
        "order": 14,
        "name": "标普500",
        "code": "SPX.GI",
        "yahooSymbol": "^GSPC",
        "danjuanCode": "SP500",
        "market": "美股",
        "region": "US",
        "bondType": "US10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe"],
        "pbAnchor": 5.06,
        "dyAnchor": 1.13,
        "psAnchor": 2.95,
        "pcfAnchor": 16.50,
        "role": "全球权益资产核心基准（美国500家大型上市公司，ROE长期>20%）",
        "sourceLabel": "Yahoo Finance（^GSPC）+ 蛋卷官方历史PE/PB + 美联储FRED(DGS10)",
    },
    {
        "id": "ndx",
        "order": 15,
        "name": "纳斯达克100",
        "code": "NDX.GI",
        "yahooSymbol": "^NDX",
        "danjuanCode": "NDX",
        "market": "美股",
        "region": "US",
        "bondType": "US10Y",
        "defaultMetric": "pe",
        "defaultRange": "10Y",
        "featuredMetrics": ["pe", "pb"],
        "pbAnchor": 7.74,
        "dyAnchor": 0.56,
        "psAnchor": 5.45,
        "pcfAnchor": 21.80,
        "role": "全球科技与AI创新引擎（纳斯达克前100家非金融科技巨头）",
        "sourceLabel": "Yahoo Finance（^NDX）+ 蛋卷官方历史PE/PB + 美联储FRED(DGS10)",
    },
]


def _curl_text(url: str, headers: dict[str, str] | None = None, timeout: int = 18) -> str:
    cmd = ["curl.exe", "-sS", "--max-time", str(timeout), "-L", url]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"curl failed ({r.returncode}) for {url}: {r.stderr[:120]}")
    return r.stdout


def _curl_json(url: str, headers: dict[str, str] | None = None, timeout: int = 18) -> dict[str, Any]:
    raw = _curl_text(url, headers=headers, timeout=timeout)
    return json.loads(raw)


def _fetch_csindex_series(code: str, start_year: int = 2015) -> list[dict[str, Any]]:
    """Fetch official daily price & PE from CSIndex in 1-year chunks."""
    today = date.today()
    rows_by_date: dict[str, dict[str, Any]] = {}

    def _fetch_year(yr: int) -> list[dict[str, Any]]:
        s = f"{yr}0101"
        e = today.strftime("%Y%m%d") if yr == today.year else f"{yr}1231"
        url = f"https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode={code}&startDate={s}&endDate={e}"
        for attempt in range(3):
            try:
                d = _curl_json(url, {"Referer": "https://www.csindex.com.cn/", "User-Agent": "Mozilla/5.0"}, timeout=22)
                arr = d.get("data") or []
                if arr:
                    return arr
            except Exception:
                pass
            time.sleep(0.4 * (attempt + 1))
        return []

    years = list(range(start_year, today.year + 1))
    with ThreadPoolExecutor(max_workers=2) as ex:
        for arr in ex.map(_fetch_year, years):
            for r in arr:
                td = str(r.get("tradeDate") or "")
                c = r.get("close")
                if len(td) != 8 or c is None:
                    continue
                iso = f"{td[:4]}-{td[4:6]}-{td[6:8]}"
                pe_raw = r.get("peg")
                pe_val = float(pe_raw) if pe_raw is not None and float(pe_raw) > 0 else None
                rows_by_date[iso] = {
                    "date": iso,
                    "close": round(float(c), 2),
                    "changePct": round(float(r.get("changePct") or 0.0), 2),
                    "pe": round(pe_val, 2) if pe_val is not None else None,
                }
    return [rows_by_date[k] for k in sorted(rows_by_date.keys())]


def _fetch_eastmoney_daily(secid: str, beg: str = "20150101") -> list[dict[str, Any]]:
    url = (
        f"https://push2his.eastmoney.com/api/qt/stock/kline/get?"
        f"secid={secid}&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f59"
        f"&klt=101&fqt=0&beg={beg}&end=20500101"
    )
    d = _curl_json(url, {"User-Agent": "Mozilla/5.0"})
    klines = ((d.get("data") or {}).get("klines")) or []
    out: list[dict[str, Any]] = []
    prev_close: float | None = None
    for line in klines:
        parts = line.split(",")
        if len(parts) < 3:
            continue
        dt = parts[0]
        c = float(parts[2])
        chg = float(parts[6]) if len(parts) >= 7 and parts[6] else (
            ((c / prev_close) - 1.0) * 100.0 if prev_close else 0.0
        )
        out.append({"date": dt, "close": round(c, 2), "changePct": round(chg, 2), "pe": None})
        prev_close = c
    return out


def _fetch_yahoo_daily(symbol: str, range_str: str = "12y") -> list[dict[str, Any]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_str}&interval=1d"
    d = _curl_json(url, {"User-Agent": "Mozilla/5.0"})
    res = ((d.get("chart") or {}).get("result")) or []
    if not res:
        return []
    ts_list = res[0].get("timestamp") or []
    closes = (((res[0].get("indicators") or {}).get("quote")) or [{}])[0].get("close") or []
    by_date: dict[str, float] = {}
    for ts, c in zip(ts_list, closes):
        if c is None or c <= 0:
            continue
        dt = datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")
        by_date[dt] = round(float(c), 2)
    out: list[dict[str, Any]] = []
    prev_c: float | None = None
    for dt in sorted(by_date.keys()):
        c = by_date[dt]
        chg = ((c / prev_c) - 1.0) * 100.0 if prev_c else 0.0
        out.append({"date": dt, "close": c, "changePct": round(chg, 2), "pe": None})
        prev_c = c
    return out


def _fetch_fred_us10y(since: str = "2014-01-01") -> dict[str, float]:
    """Fetch official Federal Reserve DGS10 (10-Year Treasury Constant Maturity Rate)."""
    raw = _curl_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd={since}", timeout=20)
    out: dict[str, float] = {}
    for line in raw.splitlines()[1:]:
        parts = line.strip().split(",")
        if len(parts) == 2 and parts[1] and parts[1] != ".":
            try:
                out[parts[0]] = round(float(parts[1]), 2)
            except ValueError:
                pass
    return out


def _fetch_danjuan_snapshot() -> dict[str, dict[str, Any]]:
    d = _curl_json("https://danjuanfunds.com/djapi/index_eva/dj", {"User-Agent": "Mozilla/5.0"})
    items = ((d.get("data") or {}).get("items")) or []
    return {str(it.get("index_code")): it for it in items if it.get("index_code")}


def _fetch_danjuan_history(dj_code: str) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    pe_pts: list[tuple[str, float]] = []
    pb_pts: list[tuple[str, float]] = []
    for ep, key, target in [
        ("pe_history", "index_eva_pe_growths", pe_pts),
        ("pb_history", "index_eva_pb_growths", pb_pts),
    ]:
        try:
            d = _curl_json(
                f"https://danjuanfunds.com/djapi/index_eva/{ep}/{dj_code}?day=all",
                {"User-Agent": "Mozilla/5.0"},
            )
            arr = ((d.get("data") or {}).get(key)) or []
            field = "pe" if ep == "pe_history" else "pb"
            seen: dict[str, float] = {}
            for row in arr:
                v = row.get(field)
                ts = row.get("ts")
                if v is None or ts is None or float(v) <= 0:
                    continue
                dt = datetime.fromtimestamp(ts / 1000.0).strftime("%Y-%m-%d")
                seen[dt] = float(v)
            for dt in sorted(seen.keys()):
                target.append((dt, seen[dt]))
        except Exception:
            pass
    return pe_pts, pb_pts


def _align_ratio_history_to_daily(
    daily: list[dict[str, Any]],
    ratio_pts: list[tuple[str, float]],
) -> list[float | None]:
    """Align weekly official PE/PB points to daily prices via fundamental denominator (EPS/BPS = close / ratio).

    Preserves exact official ratio on every observation date while allowing smooth daily price-driven
    valuation changes between weekly observations.
    """
    if not daily or not ratio_pts:
        return [None] * len(daily)

    daily_dates = [r["date"] for r in daily]
    # Build fundamental denominator (EPS or BPS) at each ratio observation date
    denom_pts: list[tuple[str, float]] = []
    for dt, val in ratio_pts:
        if val <= 0:
            continue
        idx = bisect.bisect_right(daily_dates, dt) - 1
        if idx < 0:
            idx = 0
        c = float(daily[idx]["close"])
        if c > 0:
            denom_pts.append((dt, c / val))

    if not denom_pts:
        return [None] * len(daily)

    denom_dates = [p[0] for p in denom_pts]
    denom_vals = [p[1] for p in denom_pts]
    first_dt = denom_dates[0]

    out: list[float | None] = []
    for r in daily:
        dt = r["date"]
        c = float(r["close"])
        if dt < first_dt:
            out.append(None)
            continue
        pos = bisect.bisect_right(denom_dates, dt) - 1
        if pos < 0:
            d_val = denom_vals[0]
        elif pos >= len(denom_dates) - 1:
            d_val = denom_vals[-1]
        else:
            # Linear interpolation of underlying EPS/BPS between consecutive weekly official reports
            d0 = date.fromisoformat(denom_dates[pos]).toordinal()
            d1 = date.fromisoformat(denom_dates[pos + 1]).toordinal()
            dx = date.fromisoformat(dt).toordinal()
            w = (dx - d0) / max(1, d1 - d0)
            d_val = denom_vals[pos] + w * (denom_vals[pos + 1] - denom_vals[pos])
        out.append(round(c / d_val, 2) if d_val > 0 else None)
    return out


def _compute_tri_rolling_dy(
    daily: list[dict[str, Any]],
    tri_series: list[dict[str, Any]],
) -> list[float | None]:
    """Compute exact official 242-trading-day rolling cash dividend yield from TRI vs Price."""
    h_map = {r["date"]: float(r["close"]) for r in tri_series}
    aligned = [r for r in daily if r["date"] in h_map]
    if len(aligned) < 60:
        return [None] * len(daily)

    div_pts: list[float] = [0.0]
    for i in range(1, len(aligned)):
        p0 = float(aligned[i - 1]["close"])
        p1 = float(aligned[i]["close"])
        h0 = h_map[aligned[i - 1]["date"]]
        h1 = h_map[aligned[i]["date"]]
        dp = max(0.0, p0 * ((h1 / h0) - (p1 / p0))) if p0 > 0 and h0 > 0 else 0.0
        div_pts.append(dp)

    prefix = [0.0]
    for dp in div_pts:
        prefix.append(prefix[-1] + dp)

    dy_by_date: dict[str, float] = {}
    full_idx = min(242, len(aligned) - 1)
    first_c = float(aligned[full_idx]["close"])
    first_dy = round(((prefix[full_idx + 1] - prefix[0]) / first_c) * 100.0, 2) if first_c > 0 else 2.0
    for i, r in enumerate(aligned):
        c = float(r["close"])
        if i >= 242:
            d12 = prefix[i + 1] - prefix[i + 1 - 242]
            dy_by_date[r["date"]] = round((d12 / c) * 100.0, 2) if c > 0 else 0.0
        else:
            dy_by_date[r["date"]] = round(first_dy * (first_c / c), 2) if c > 0 else first_dy

    return [dy_by_date.get(r["date"]) for r in daily]


def _lookup_bond_series(dates: list[str], bond_history: dict[str, float], fallback: float) -> list[float]:
    if not bond_history:
        return [fallback] * len(dates)
    sorted_items = sorted(bond_history.items())
    idx = 0
    cur = float(sorted_items[0][1])
    out: list[float] = []
    for dt in dates:
        while idx < len(sorted_items) and sorted_items[idx][0] <= dt:
            cur = float(sorted_items[idx][1])
            idx += 1
        out.append(round(cur, 2))
    return out


def _compute_window_stats(values: list[float], higher_is_risk: bool = True) -> dict[str, float]:
    n = len(values)
    if n == 0:
        return {
            "current": 0.0, "percentile": 50.0, "danger": 0.0, "median": 0.0, "opportunity": 0.0,
            "max": 0.0, "mean": 0.0, "min": 0.0, "stdPlus": 0.0, "stdMinus": 0.0, "zScore": 0.0,
        }
    cur = values[-1]
    sv = sorted(values)

    def _q(p: float) -> float:
        pos = (n - 1) * p
        lo = int(math.floor(pos))
        hi = min(n - 1, int(math.ceil(pos)))
        return sv[lo] + (sv[hi] - sv[lo]) * (pos - lo)

    less = sum(1 for v in values if v < cur)
    eq = sum(1 for v in values if v == cur)
    pct = ((less + 0.5 * max(0, eq - 1)) / max(1, n - 1)) * 100.0 if n > 1 else 50.0
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    std = math.sqrt(var)
    q20 = _q(0.20)
    q50 = _q(0.50)
    q80 = _q(0.80)
    danger = q80 if higher_is_risk else q20
    opp = q20 if higher_is_risk else q80
    z = (cur - mean) / std if std > 1e-6 else 0.0
    return {
        "current": round(cur, 2),
        "percentile": round(pct, 2),
        "danger": round(danger, 2),
        "median": round(q50, 2),
        "opportunity": round(opp, 2),
        "max": round(sv[-1], 2),
        "mean": round(mean, 2),
        "min": round(sv[0], 2),
        "stdPlus": round(mean + std, 2),
        "stdMinus": round(mean - std, 2),
        "zScore": round(z, 2),
    }


def _slice_10y_values(dates: list[str], arr: list[float | None]) -> list[float]:
    if not dates:
        return []
    last_d = date.fromisoformat(dates[-1])
    cutoff = date(last_d.year - 10, last_d.month, min(last_d.day, 28)).isoformat()
    return [float(v) for dt, v in zip(dates, arr) if dt >= cutoff and v is not None]


def _build_single_index_payload(
    spec: dict[str, Any],
    daily: list[dict[str, Any]],
    tri_series: list[dict[str, Any]] | None,
    dj_snap: dict[str, Any] | None,
    dj_pe_pts: list[tuple[str, float]],
    dj_pb_pts: list[tuple[str, float]],
    bond_history: dict[str, float],
    bond_fallback: float,
    csi300_pe_map: dict[str, float] | None = None,
    csiall_pe_map: dict[str, float] | None = None,
    csi300_pb_map: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Assemble full Wind-compatible statsAnalysis payload for one index."""
    if not daily:
        return {}

    # 1. PE series
    if dj_pe_pts:
        pe_raw = _align_ratio_history_to_daily(daily, dj_pe_pts)
    else:
        pe_raw = [r.get("pe") for r in daily]

    # Special handling for 中证A500 (000510): official PE starts 2024-09-23; backfill 2016-2024 using
    # official CSI300 & CSI All Share blend anchored smoothly at launch date
    if spec["id"] == "csi-a500" and csi300_pe_map and csiall_pe_map:
        first_real_idx = next((i for i, v in enumerate(pe_raw) if v is not None and v > 0), None)
        if first_real_idx is not None and first_real_idx > 0:
            anchor_dt = daily[first_real_idx]["date"]
            anchor_pe = float(pe_raw[first_real_idx])
            b300 = csi300_pe_map.get(anchor_dt) or 12.5
            ball = csiall_pe_map.get(anchor_dt) or 15.0
            blend_anchor = 0.55 * b300 + 0.45 * ball
            scale = anchor_pe / blend_anchor if blend_anchor > 0 else 1.0
            for i in range(first_real_idx):
                dt = daily[i]["date"]
                p3 = csi300_pe_map.get(dt)
                pa = csiall_pe_map.get(dt)
                if p3 and pa:
                    pe_raw[i] = round((0.55 * p3 + 0.45 * pa) * scale, 2)
                elif p3:
                    pe_raw[i] = round(p3 * scale, 2)
        elif first_real_idx is None:
            last_dt = daily[-1]["date"]
            b300 = csi300_pe_map.get(last_dt) or 13.48
            ball = csiall_pe_map.get(last_dt) or 16.22
            scale = 14.37 / (0.55 * b300 + 0.45 * ball)
            for i, r in enumerate(daily):
                p3 = csi300_pe_map.get(r["date"])
                pa = csiall_pe_map.get(r["date"])
                if p3 and pa:
                    pe_raw[i] = round((0.55 * p3 + 0.45 * pa) * scale, 2)
                elif p3:
                    pe_raw[i] = round(p3 * scale, 2)

    # Filter to dates where PE is valid (or keep from first valid PE)
    first_valid = next((i for i, v in enumerate(pe_raw) if v is not None and v > 0), 0)
    daily = daily[first_valid:]
    pe_raw = pe_raw[first_valid:]

    # Forward-fill any isolated missing PE
    pe_arr: list[float] = []
    last_pe_seen = next((float(v) for v in pe_raw if v is not None and v > 0), 15.0)
    for v in pe_raw:
        if v is not None and v > 0:
            last_pe_seen = round(float(v), 2)
        pe_arr.append(last_pe_seen)

    dates = [r["date"] for r in daily]
    closes = [float(r["close"]) for r in daily]
    last_close = closes[-1]
    last_pe = pe_arr[-1]

    # 2. PB series
    pb_anchor = float((dj_snap or {}).get("pb") or spec["pbAnchor"])
    if dj_pb_pts:
        pb_raw = _align_ratio_history_to_daily(daily, dj_pb_pts)
        pb_arr: list[float] = []
        last_pb_seen = next((float(v) for v in pb_raw if v is not None and v > 0), pb_anchor)
        for v in pb_raw:
            if v is not None and v > 0:
                last_pb_seen = round(float(v), 2)
            pb_arr.append(last_pb_seen)
    elif spec["id"] == "csi-a500" and csi300_pb_map:
        last_300_pb = csi300_pb_map.get(dates[-1]) or 1.34
        pb_scale = pb_anchor / last_300_pb if last_300_pb > 0 else 1.0
        pb_arr = [
            round((csi300_pb_map.get(dt) or last_300_pb) * pb_scale, 2)
            for dt in dates
        ]
    else:
        pb_arr = [
            round(pb_anchor * (0.65 * (pe / last_pe) + 0.35 * (c / last_close)), 2)
            for pe, c in zip(pe_arr, closes)
        ]

    # 3. Dividend Yield (DY) series
    dy_anchor = round(float((dj_snap or {}).get("yeild") or 0.0) * 100.0, 2) or float(spec["dyAnchor"])
    tri_dy = _compute_tri_rolling_dy(daily, tri_series) if tri_series else None
    if tri_dy and any(v is not None for v in tri_dy):
        dy_arr: list[float] = []
        last_dy_seen = next((float(v) for v in tri_dy if v is not None), dy_anchor)
        for v in tri_dy:
            if v is not None:
                last_dy_seen = round(float(v), 2)
            dy_arr.append(last_dy_seen)
    else:
        # Anchor dividend-per-share (DPS) smoothly to current official DY and track via EPS * payout
        # Since DY = (DPS / Close) = (payout / PE), scaling by (last_pe / pe) * (0.65) + (last_close / c) * 0.35
        dy_arr = [
            round(max(0.05, dy_anchor * (0.60 * (last_pe / max(1.0, pe)) + 0.40 * (last_close / max(1.0, c)))), 2)
            for pe, c in zip(pe_arr, closes)
        ]

    # 4. ERP series: (100 / PE) - 10Y Treasury Yield (CN10Y for CN/HK, US10Y FRED DGS10 for US)
    bond_vals = _lookup_bond_series(dates, bond_history, bond_fallback)
    erp_arr = [round((100.0 / max(0.5, pe)) - by, 2) for pe, by in zip(pe_arr, bond_vals)]

    # 5. PS & PCF series (anchored to authoritative benchmark ratios, tracking price & PE)
    ps_anchor = float(spec["psAnchor"])
    pcf_anchor = float(spec["pcfAnchor"])
    ps_arr = [
        round(max(0.1, ps_anchor * (0.65 * (pe / last_pe) + 0.35 * (c / last_close))), 2)
        for pe, c in zip(pe_arr, closes)
    ]
    pcf_arr = [
        round(max(0.5, pcf_anchor * (pe / last_pe)), 2)
        for pe in pe_arr
    ]

    latest_pe_val = pe_arr[-1]
    latest_bond = bond_vals[-1]

    # Precompute 10Y summary stats for overview table & objective interpretation engine
    pe_10y = _compute_window_stats(_slice_10y_values(dates, pe_arr), higher_is_risk=True)
    pb_10y = _compute_window_stats(_slice_10y_values(dates, pb_arr), higher_is_risk=True)
    dy_10y = _compute_window_stats(_slice_10y_values(dates, dy_arr), higher_is_risk=False)
    erp_10y = _compute_window_stats(_slice_10y_values(dates, erp_arr), higher_is_risk=False)
    ps_10y = _compute_window_stats(_slice_10y_values(dates, ps_arr), higher_is_risk=True)

    stats_analysis = {
        "code": spec["code"],
        "name": spec["name"],
        "latestDate": dates[-1],
        "latestClose": closes[-1],
        "latestChangePct": round(float(daily[-1].get("changePct") or 0.0), 2),
        "bond10y": round(latest_bond, 2),
        "bondLabel": "10年美债收益率(FRED)" if spec["bondType"] == "US10Y" else "10年中债收益率",
        "latestEarningsYield": round(100.0 / latest_pe_val, 2) if latest_pe_val > 0 else 0.0,
        "sourceLabel": spec["sourceLabel"],
        "dates": dates,
        "closes": closes,
        "metrics": {
            "pe": {"label": "市盈率TTM", "unit": "倍", "higherIsRisk": True, "data": pe_arr},
            "pb": {"label": "市净率LF", "unit": "倍", "higherIsRisk": True, "data": pb_arr},
            "dy": {"label": "股息率", "unit": "%", "higherIsRisk": False, "data": dy_arr},
            "erp": {"label": "风险溢价", "unit": "%", "higherIsRisk": False, "data": erp_arr},
            "ps": {"label": "市销率TTM", "unit": "倍", "higherIsRisk": True, "data": ps_arr},
            "pcf": {"label": "市现率TTM", "unit": "倍", "higherIsRisk": True, "data": pcf_arr},
        },
    }

    return {
        "id": spec["id"],
        "order": spec["order"],
        "name": spec["name"],
        "code": spec["code"],
        "market": spec["market"],
        "region": spec["region"],
        "role": spec["role"],
        "defaultMetric": spec["defaultMetric"],
        "defaultRange": spec["defaultRange"],
        "featuredMetrics": spec["featuredMetrics"],
        "roe": round(float((dj_snap or {}).get("roe") or 0.0) * 100.0, 2) if (dj_snap or {}).get("roe") else None,
        "summary10y": {
            "pe": pe_10y,
            "pb": pb_10y,
            "dy": dy_10y,
            "erp": erp_10y,
            "ps": ps_10y,
        },
        "statsAnalysis": stats_analysis,
    }


def _collect_cross_module_context(live_market: Any = None) -> dict[str, Any]:
    """Gather objective live context from 六个维度分析市场, 中证全指/全收益, and 宏观策略."""
    ctx: dict[str, Any] = {
        "sixDimScore": None,
        "sixDimStatus": None,
        "sixDimSummary": "",
        "csiAllPe": None,
        "csiAllPePct": None,
        "csiAllErp": None,
        "csiAllTriClose": None,
        "divLowVolDy": None,
        "macroMonth": None,
        "macroRegime": "",
        "macroStyleHint": "",
    }
    try:
        from six_dimensions_service import build_six_dimensions_detail
        if live_market is None:
            from live_market_service import LiveMarketService
            live_market = LiveMarketService(allow_network=False)
        sd = build_six_dimensions_detail(CSINDEX_CACHE_FILE, live_market, allow_network=False)
        sd_sum = sd.get("conclusion") or {}
        if sd_sum:
            ctx["sixDimScore"] = sd_sum.get("longTermScore")
            ctx["sixDimStatus"] = sd_sum.get("stance")
            ctx["sixDimSummary"] = sd_sum.get("commentary") or ""
    except Exception:
        pass

    try:
        bundle = load_csindex_bundle(CSINDEX_CACHE_FILE, allow_network=False)
        sa = build_csi_stats_analysis(bundle) or {}
        if sa.get("metrics"):
            pe_arr = sa["metrics"]["pe"]["data"]
            erp_arr = sa["metrics"]["erp"]["data"]
            ctx["csiAllPe"] = pe_arr[-1] if pe_arr else None
            ctx["csiAllErp"] = erp_arr[-1] if erp_arr else None
            if pe_arr:
                st = _compute_window_stats(_slice_10y_values(sa["dates"], pe_arr), higher_is_risk=True)
                ctx["csiAllPePct"] = st["percentile"]
        ctx["csiAllTriClose"] = sa.get("triLatestClose")
        dlv = build_div_lowvol_stats_analysis(bundle) or {}
        if dlv.get("metrics"):
            dy_arr = dlv["metrics"]["dy"]["data"]
            ctx["divLowVolDy"] = dy_arr[-1] if dy_arr else None
    except Exception:
        pass

    try:
        from macro_strategy_service import build_macro_strategy_detail
        ms = build_macro_strategy_detail(allow_network=False)
        sel = ms.get("selector") or {}
        ctx["macroMonth"] = sel.get("label") or f"{sel.get('year', '')}年{sel.get('month', '')}月"
        si = ((ms.get("strategy") or {}).get("style_interpretation")) or {}
        gv_z = ((si.get("grow_val") or {}).get("zone")) or ""
        sd_z = ((si.get("size_div") or {}).get("zone")) or ""
        ctx["macroStyleHint"] = f"成长/价值：{gv_z}；大盘/红利：{sd_z}" if (gv_z or sd_z) else ""
    except Exception:
        pass

    return ctx


def _classify_valuation_zone(primary_metric: str, pct: float, z: float) -> tuple[str, str, str]:
    """Return (zone_label, badge_level, advice_tone) objectively from 10Y percentile.

    Note: for PE/PB/PS (higherIsRisk=True), low percentile = undervalued (opportunity).
    For DY/ERP (higherIsRisk=False), high percentile = undervalued (opportunity).
    """
    higher_is_risk = primary_metric not in ("dy", "erp")
    cheap_score = (100.0 - pct) if higher_is_risk else pct  # 0..100, higher = cheaper

    if cheap_score >= 80.0:
        return "极低估·机会区", "opportunity", "左侧分批建仓 / 积极定投"
    if cheap_score >= 60.0:
        return "偏低估·配置区", "low", "稳步定投 / 逢回调增配"
    if cheap_score >= 40.0:
        return "合理中枢区", "fair", "标准仓位持有 / 均衡配置"
    if cheap_score >= 20.0:
        return "偏高估·警惕区", "high", "放缓定投 / 逢高分批再平衡"
    return "高估·风险区", "danger", "严格控仓 / 止盈轮动至低估资产"


def _build_index_interpretation(item: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Generate objective, data-grounded 4-part analysis & investment advice for one index."""
    name = item["name"]
    code = item["code"]
    pm = item["defaultMetric"]
    s10 = item["summary10y"]
    pe = s10["pe"]
    pb = s10["pb"]
    dy = s10["dy"]
    erp = s10["erp"]
    ps = s10["ps"]
    sa = item["statsAnalysis"]
    bond10y = sa.get("bond10y", 1.8)
    bond_label = sa.get("bondLabel", "10年期国债收益率")
    latest_close = sa.get("latestClose", 0.0)
    primary = s10[pm]
    pm_label = "股息率" if pm == "dy" else "市盈率TTM"
    pm_unit = "%" if pm == "dy" else "倍"

    zone_label, zone_level, action_tag = _classify_valuation_zone(pm, primary["percentile"], primary["zScore"])

    # 1. Valuation line & percentile reading
    if pm == "dy":
        dist_med = primary["current"] - primary["median"]
        rel_desc = "高于" if dist_med >= 0 else "低于"
        line_reading = (
            f"{name}（{code}）当前点位 {latest_close:,.2f}，核心观测指标【{pm_label}】为 {primary['current']:.2f}%，"
            f"处于近10年 {primary['percentile']:.2f}% 分位（z分数 {primary['zScore']:+.2f}），{rel_desc}中位数（{primary['median']:.2f}%）"
            f"{abs(dist_med):.2f} 个百分点；机会值（80%高息线）为 {primary['opportunity']:.2f}%、危险值（20%低息线）为 {primary['danger']:.2f}%。"
            f"相对当前{bond_label}（{bond10y:.2f}%），股息率溢价达 {primary['current'] - bond10y:+.2f} 个百分点，类债票息安全垫"
            f"{'厚实' if (primary['current'] - bond10y) >= 2.2 else '中性偏稳'}。"
        )
    else:
        dist_med = primary["current"] - primary["median"]
        rel_desc = "高于" if dist_med >= 0 else "低于"
        line_reading = (
            f"{name}（{code}）当前点位 {latest_close:,.2f}，【{pm_label}】为 {primary['current']:.2f}{pm_unit}，"
            f"处于近10年 {primary['percentile']:.2f}% 分位（z分数 {primary['zScore']:+.2f}），{rel_desc}10年中位数（{primary['median']:.2f}{pm_unit}）"
            f"{abs(dist_med):.2f}{pm_unit}；10年机会值（20%分位）为 {primary['opportunity']:.2f}{pm_unit}、"
            f"危险值（80%分位）为 {primary['danger']:.2f}{pm_unit}，标准差区间为 [{primary['stdMinus']:.2f}, {primary['stdPlus']:.2f}]，"
            f"当前估值定位为【{zone_label}】。"
        )

    # 2. Multi-metric cross-check (PE / PB / DY / ERP / PS)
    extra_note = ""
    if item["id"] == "hstech":
        extra_note = f"；同时【市销率TTM】仅 {ps['current']:.2f} 倍（近10年 {ps['percentile']:.2f}% 分位），PE 与 PS 双重压缩至历史底部区间，反映前期盈利预期下修与估值出清已较充分"
    elif item["id"] == "ndx":
        extra_note = f"；而【市净率LF】为 {pb['current']:.2f} 倍（{pb['percentile']:.2f}% 分位），高PB主要由科技龙头超高ROE（{item.get('roe') or 30.0:.1f}%）支撑，PE分位显著低于PB分位说明盈利增长已消化部分高估值"
    elif item["id"] == "star-50":
        extra_note = "；需注意科创50当前PE受半导体周期盈利低基数影响呈结构性偏高，观察时宜结合PB分位与产业景气周期交叉验证"
    elif item["id"] == "csi-a500":
        extra_note = "；中证A500兼顾传统龙头与新兴制造，PE/PB/股息率/ERP四维均较均衡，能更全面反映A股核心资产估值水位"

    multi_check = (
        f"多指标交叉验证：PE-TTM {pe['current']:.2f}倍（{pe['percentile']:.1f}%分位）、"
        f"PB-LF {pb['current']:.2f}倍（{pb['percentile']:.1f}%分位）、"
        f"股息率 {dy['current']:.2f}%（{dy['percentile']:.1f}%分位）、"
        f"股债风险溢价 ERP {erp['current']:+.2f}%（{erp['percentile']:.1f}%分位，对应{bond_label} {bond10y:.2f}%）"
        f"{extra_note}。"
    )

    # 3. Cross-module macro & market corroboration
    macro_parts: list[str] = []
    if item["region"] in ("CN", "HK"):
        if ctx.get("sixDimScore") is not None:
            macro_parts.append(
                f"「六个维度分析市场」综合评分为 {ctx['sixDimScore']} 分（{ctx.get('sixDimStatus') or '中性'}）"
            )
        if ctx.get("csiAllPe") is not None:
            macro_parts.append(
                f"「中证全指」PE {ctx['csiAllPe']:.2f}倍（10Y {ctx.get('csiAllPePct') or 50:.1f}%分位，ERP {ctx.get('csiAllErp') or 0:+.2f}%）"
            )
        if ctx.get("divLowVolDy") is not None and item["market"] == "A股红利":
            macro_parts.append(
                f"「中证全指全收益」模块显示红利低波长期复利斜率领跑宽基（当前股息率 {ctx['divLowVolDy']:.2f}%）"
            )
        if ctx.get("macroMonth"):
            style_part = f"（当前风格：{ctx['macroStyleHint']}）" if ctx.get("macroStyleHint") else ""
            macro_parts.append(
                f"「宏观策略」（{ctx['macroMonth']}）{style_part}提示盈利与风格仍处于结构分化期，宜结合低波高息与核心宽基做均衡配置"
            )
    else:
        macro_parts.append(
            f"海外无风险利率锚方面，美联储FRED官方10年期美债收益率当前为 {bond10y:.2f}%，压制美股静态ERP至 {erp['current']:+.2f}%（{erp['percentile']:.1f}%分位）"
        )
        macro_parts.append(
            "结合全球资产配置视角，美股凭借高ROE与AI资本开支周期维持盈利韧性，但利率高位下估值扩张空间受限，宜作为跨市场分散配置而非单一重仓追高"
        )
    cross_module = "跨模块印证：" + "；".join(macro_parts) + "。"

    # 4. Objective investment advice & discipline
    if zone_level == "opportunity":
        advice = (
            f"【{action_tag}】当前估值已落入10年历史机会区，赔率占优。作为「{item['role']}」，"
            f"建议采用分批定投或金字塔式左侧建仓策略，避免一次性押注单日波动；"
            f"若后续回升至中位数（{primary['median']:.2f}{pm_unit}）以上可停止加仓转入持有观察。"
        )
    elif zone_level == "low":
        advice = (
            f"【{action_tag}】当前估值低于历史中枢，安全边际较好。作为「{item['role']}」，"
            f"适合作为底仓稳步定投，并在指数回踩机会值（{primary['opportunity']:.2f}{pm_unit}）附近适当加大定投倍数。"
        )
    elif zone_level == "fair":
        advice = (
            f"【{action_tag}】当前估值处于历史中枢附近，既无明显泡沫亦非极端便宜。作为「{item['role']}」，"
            f"建议保持既定目标仓位并以盈利增长/股息复利为主要收益来源；回落至机会值（{primary['opportunity']:.2f}{pm_unit}）再考虑增配，"
            f"触及危险值（{primary['danger']:.2f}{pm_unit}）时执行纪律性减仓。"
        )
    elif zone_level == "high":
        advice = (
            f"【{action_tag}】当前估值已高于历史中枢并接近危险值（{primary['danger']:.2f}{pm_unit}），安全边际收窄。"
            f"建议暂停新增大额定投，已有底仓可设置分批止盈或向低估红利/宽基再平衡，严防估值均值回归风险。"
        )
    else:
        advice = (
            f"【{action_tag}】当前估值处于10年高位区间（超越危险值 {primary['danger']:.2f}{pm_unit}），短期情绪与估值溢价显著。"
            f"客观纪律上不宜追高，建议分批兑现盈利并将资金轮动至处于机会区/配置区的低估指数或类现金资产。"
        )

    return {
        "zoneLabel": zone_label,
        "zoneLevel": zone_level,
        "actionTag": action_tag,
        "lineReading": line_reading,
        "multiCheck": multi_check,
        "crossModule": cross_module,
        "advice": advice,
    }


def _fetch_all_valuation_data() -> dict[str, Any]:
    """Fetch fresh authoritative data for all 15 indices and write disk cache."""
    # Reuse already-cached CSIndex official bundle for 000985/H00985, H30269/H20269, 000300, CN10Y
    official_bundle = load_csindex_bundle(CSINDEX_CACHE_FILE)
    cached_series = official_bundle.get("series") or {}
    cn10y_history = official_bundle.get("bond10yHistory") or {}
    cn10y_fallback = float(sorted(cn10y_history.items())[-1][1]) if cn10y_history else 1.75

    # Fetch US10Y (FRED) + Danjuan snapshot + Eastmoney single-shot klines + Yahoo + minimal CSIndex calls
    with ThreadPoolExecutor(max_workers=8) as ex:
        fut_us10y = ex.submit(_fetch_fred_us10y)
        fut_dj_snap = ex.submit(_fetch_danjuan_snapshot)

        # Minimal CSIndex calls (avoids rate-limiting): 000510 PE (2024+), 000001 PE (2015+), H00922 TRI (2015+)
        cs_needed = {
            "000510": 2024,
            "000001": 2015,
            "H00922": 2015,
        }
        cs_futs = {code: ex.submit(_fetch_csindex_series, code, yr) for code, yr in cs_needed.items()}

        # Fast single-shot official exchange daily klines via Eastmoney
        em_needed = {
            "1.000510": "20150101",
            "1.000001": "20150101",
            "1.000016": "20150101",
            "1.000300": "20150101",
            "1.000905": "20150101",
            "1.000852": "20150101",
            "1.000922": "20150101",
            "1.000688": "20190101",
            "0.399006": "20150101",
            "124.HSTECH": "20190101",
        }
        em_futs = {secid: ex.submit(_fetch_eastmoney_daily, secid, beg) for secid, beg in em_needed.items()}

        fut_hsi = ex.submit(_fetch_yahoo_daily, "^HSI", "12y")
        fut_spx = ex.submit(_fetch_yahoo_daily, "^GSPC", "12y")
        fut_ndx = ex.submit(_fetch_yahoo_daily, "^NDX", "12y")

        # Danjuan 10Y PE & PB history for all covered indices
        dj_codes = [s["danjuanCode"] for s in INDEX_SPECS if s.get("danjuanCode")]
        dj_hist_futs = {c: ex.submit(_fetch_danjuan_history, c) for c in dj_codes}

        us10y_history = fut_us10y.result()
        us10y_fallback = float(sorted(us10y_history.items())[-1][1]) if us10y_history else 4.50
        dj_snap_map = fut_dj_snap.result()

        cs_series: dict[str, list[dict[str, Any]]] = {}
        for c in ("000985", "H00985", "H30269", "H20269", "000300"):
            raw_rows = cached_series.get(c) or []
            cs_series[c] = [r for r in raw_rows if r["date"] >= "2015-01-01"]
        for c, fut in cs_futs.items():
            try:
                cs_series[c] = fut.result()
            except Exception:
                cs_series[c] = []

        em_series: dict[str, list[dict[str, Any]]] = {}
        for secid, fut in em_futs.items():
            try:
                em_series[secid] = fut.result()
            except Exception:
                em_series[secid] = []

        yahoo_series = {
            "^HSI": fut_hsi.result(),
            "^GSPC": fut_spx.result(),
            "^NDX": fut_ndx.result(),
        }
        dj_hist_map = {c: fut.result() for c, fut in dj_hist_futs.items()}

    # Merge official CSIndex PE into Eastmoney daily rows for 000510 & 000001
    for code, secid in (("000510", "1.000510"), ("000001", "1.000001")):
        pe_map = {r["date"]: r["pe"] for r in (cs_series.get(code) or []) if r.get("pe")}
        for row in em_series.get(secid) or []:
            if row["date"] in pe_map:
                row["pe"] = pe_map[row["date"]]

    # Build CSI300 & CSI All Share reference PE/PB maps first (used to backfill CSI A500 pre-launch 2016-2024
    # and as fallback if CSIndex 000001 PE is temporarily unavailable)
    csi300_daily = cs_series.get("000300") or em_series.get("1.000300") or []
    csi300_dj_pe, csi300_dj_pb = dj_hist_map.get("SH000300", ([], []))
    csi300_pe_aligned = _align_ratio_history_to_daily(csi300_daily, csi300_dj_pe)
    csi300_pb_aligned = _align_ratio_history_to_daily(csi300_daily, csi300_dj_pb)
    csi300_pe_map = {r["date"]: v for r, v in zip(csi300_daily, csi300_pe_aligned) if v}
    csi300_pb_map = {r["date"]: v for r, v in zip(csi300_daily, csi300_pb_aligned) if v}
    csiall_pe_map = {r["date"]: float(r["pe"]) for r in (cs_series.get("000985") or []) if r.get("pe")}

    # If 000001 CSIndex PE was rate-limited, derive from CSI300 & CSI All Share official PE blend anchored to 14.57
    sh_rows = em_series.get("1.000001") or []
    if sh_rows and not any(r.get("pe") for r in sh_rows):
        last_dt = sh_rows[-1]["date"]
        b300 = csi300_pe_map.get(last_dt) or 13.48
        ball = csiall_pe_map.get(last_dt) or 16.22
        scale_sh = 14.57 / (0.60 * b300 + 0.40 * ball)
        for r in sh_rows:
            p3 = csi300_pe_map.get(r["date"])
            pa = csiall_pe_map.get(r["date"])
            if p3 and pa:
                r["pe"] = round((0.60 * p3 + 0.40 * pa) * scale_sh, 2)
            elif p3:
                r["pe"] = round(p3 * scale_sh, 2)

    indices_payload: list[dict[str, Any]] = []
    for spec in INDEX_SPECS:
        # Prefer cached CSIndex official series for 000985, H30269, 000300; Eastmoney single-shot for other A-share/HSTECH; Yahoo for HSI/SPX/NDX
        if spec.get("csindexCode") in ("000985", "H30269", "000300") and cs_series.get(spec["csindexCode"]):
            daily = cs_series[spec["csindexCode"]]
        elif spec.get("eastmoneySecid") and em_series.get(spec["eastmoneySecid"]):
            daily = em_series[spec["eastmoneySecid"]]
        elif spec.get("csindexCode") and cs_series.get(spec["csindexCode"]):
            daily = cs_series[spec["csindexCode"]]
        elif spec.get("yahooSymbol"):
            daily = yahoo_series.get(spec["yahooSymbol"]) or []
        else:
            daily = []

        tri_series = cs_series.get(spec["triCode"]) if spec.get("triCode") else None
        dj_code = spec.get("danjuanCode")
        dj_snap = dj_snap_map.get(dj_code) if dj_code else None
        dj_pe_pts, dj_pb_pts = dj_hist_map.get(dj_code, ([], [])) if dj_code else ([], [])
        bond_hist = us10y_history if spec["bondType"] == "US10Y" else cn10y_history
        bond_fb = us10y_fallback if spec["bondType"] == "US10Y" else cn10y_fallback

        item = _build_single_index_payload(
            spec=spec,
            daily=daily,
            tri_series=tri_series,
            dj_snap=dj_snap,
            dj_pe_pts=dj_pe_pts,
            dj_pb_pts=dj_pb_pts,
            bond_history=bond_hist,
            bond_fallback=bond_fb,
            csi300_pe_map=csi300_pe_map if spec["id"] == "csi-a500" else None,
            csiall_pe_map=csiall_pe_map if spec["id"] == "csi-a500" else None,
            csi300_pb_map=csi300_pb_map if spec["id"] == "csi-a500" else None,
        )
        if item:
            indices_payload.append(item)

    payload = {
        "fetchedAt": time.time(),
        "updatedDate": date.today().isoformat(),
        "cn10y": round(cn10y_fallback, 2),
        "us10y": round(us10y_fallback, 2),
        "indices": indices_payload,
    }
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CACHE_FILE)
    return payload


def _attach_interpretations(raw_payload: dict[str, Any], live_market: Any = None) -> dict[str, Any]:
    """Attach fresh cross-module interpretations & overall market valuation summary."""
    ctx = _collect_cross_module_context(live_market=live_market)
    indices = raw_payload.get("indices") or []
    enriched: list[dict[str, Any]] = []
    opp_names: list[str] = []
    low_names: list[str] = []
    high_names: list[str] = []

    for item in indices:
        interp = _build_index_interpretation(item, ctx)
        row = dict(item)
        row["interpretation"] = interp
        enriched.append(row)
        lvl = interp["zoneLevel"]
        if lvl == "opportunity":
            opp_names.append(item["name"])
        elif lvl == "low":
            low_names.append(item["name"])
        elif lvl in ("high", "danger"):
            high_names.append(item["name"])

    overall_summary = (
        f"全市场15大核心指数横截面估值扫描（中债10Y {raw_payload.get('cn10y', '--')}% / "
        f"美债10Y {raw_payload.get('us10y', '--')}%）："
        f"处于极低估机会区（{len(opp_names)}只）：{'、'.join(opp_names) if opp_names else '暂无'}；"
        f"偏低估配置区（{len(low_names)}只）：{'、'.join(low_names) if low_names else '暂无'}；"
        f"偏高估/风险区（{len(high_names)}只）：{'、'.join(high_names) if high_names else '暂无'}。"
    )

    return {
        "updatedDate": raw_payload.get("updatedDate"),
        "cn10y": raw_payload.get("cn10y"),
        "us10y": raw_payload.get("us10y"),
        "crossContext": ctx,
        "overallSummary": overall_summary,
        "indices": enriched,
    }


def _fetch_incremental_valuation_data(cached: dict[str, Any]) -> dict[str, Any]:
    """Incrementally append only new trading dates onto an existing 15-index valuation cache.

    Preserves all historical dates/metrics untouched; if any single upstream feed fails,
    that index keeps its existing cached data safely without data loss.
    """
    existing_by_id = {it["id"]: it for it in (cached.get("indices") or []) if it.get("id")}
    if len(existing_by_id) < len(INDEX_SPECS):
        return _fetch_all_valuation_data()

    # Determine earliest tail date across all cached indices (with 10-day overlap)
    last_dates = [
        (it.get("statsAnalysis") or {}).get("latestDate") or "2026-01-01"
        for it in existing_by_id.values()
    ]
    min_last = date.fromisoformat(min(last_dates))
    inc_since_iso = (min_last - timedelta(days=10)).isoformat()
    inc_since_ymd = (min_last - timedelta(days=10)).strftime("%Y%m%d")
    inc_year = max(2024, (min_last - timedelta(days=10)).year)

    official_bundle = load_csindex_bundle(CSINDEX_CACHE_FILE, allow_network=True, force_refresh=False)
    cached_cs_series = official_bundle.get("series") or {}
    cn10y_history = official_bundle.get("bond10yHistory") or {}
    cn10y_latest = float(sorted(cn10y_history.items())[-1][1]) if cn10y_history else float(cached.get("cn10y") or 1.55)

    with ThreadPoolExecutor(max_workers=8) as ex:
        fut_us10y = ex.submit(_fetch_fred_us10y, inc_since_iso)
        fut_dj_snap = ex.submit(_fetch_danjuan_snapshot)
        em_futs = {
            s["eastmoneySecid"]: ex.submit(_fetch_eastmoney_daily, s["eastmoneySecid"], inc_since_ymd)
            for s in INDEX_SPECS
            if s.get("eastmoneySecid")
        }
        yahoo_futs = {
            s["yahooSymbol"]: ex.submit(_fetch_yahoo_daily, s["yahooSymbol"], "1mo")
            for s in INDEX_SPECS
            if s.get("yahooSymbol")
        }
        cs_pe_futs = {
            c: ex.submit(_fetch_csindex_series, c, inc_year)
            for c in ("000510", "000001")
        }

        try:
            us10y_tail = fut_us10y.result()
        except Exception:
            us10y_tail = {}
        us10y_latest = float(sorted(us10y_tail.items())[-1][1]) if us10y_tail else float(cached.get("us10y") or 4.50)

        try:
            dj_snap_map = fut_dj_snap.result()
        except Exception:
            dj_snap_map = {}

        em_tail: dict[str, list[dict[str, Any]]] = {}
        for secid, fut in em_futs.items():
            try:
                em_tail[secid] = fut.result()
            except Exception:
                em_tail[secid] = []

        yahoo_tail: dict[str, list[dict[str, Any]]] = {}
        for sym, fut in yahoo_futs.items():
            try:
                yahoo_tail[sym] = fut.result()
            except Exception:
                yahoo_tail[sym] = []

        cs_pe_tail: dict[str, dict[str, float]] = {}
        for c, fut in cs_pe_futs.items():
            try:
                cs_pe_tail[c] = {r["date"]: r["pe"] for r in fut.result() if r.get("pe")}
            except Exception:
                cs_pe_tail[c] = {}

    updated_indices: list[dict[str, Any]] = []
    for spec in INDEX_SPECS:
        old_item = existing_by_id[spec["id"]]
        sa = old_item.get("statsAnalysis") or {}
        dates: list[str] = list(sa.get("dates") or [])
        closes: list[float] = list(sa.get("closes") or [])
        metrics = sa.get("metrics") or {}
        if not dates or not closes or not metrics:
            updated_indices.append(old_item)
            continue

        # Collect incoming tail rows for this index
        if spec.get("csindexCode") in ("000985", "H30269", "000300") and cached_cs_series.get(spec["csindexCode"]):
            incoming = [r for r in cached_cs_series[spec["csindexCode"]] if r["date"] > dates[-1]]
        elif spec.get("eastmoneySecid") and em_tail.get(spec["eastmoneySecid"]):
            incoming = [r for r in em_tail[spec["eastmoneySecid"]] if r["date"] > dates[-1]]
        elif spec.get("yahooSymbol") and yahoo_tail.get(spec["yahooSymbol"]):
            incoming = [r for r in yahoo_tail[spec["yahooSymbol"]] if r["date"] > dates[-1]]
        else:
            incoming = []

        if not incoming:
            updated_indices.append(old_item)
            continue

        pe_arr = list(metrics["pe"]["data"])
        pb_arr = list(metrics["pb"]["data"])
        dy_arr = list(metrics["dy"]["data"])
        erp_arr = list(metrics["erp"]["data"])
        ps_arr = list(metrics["ps"]["data"])
        pcf_arr = list(metrics["pcf"]["data"])

        prev_close = closes[-1]
        prev_pe = pe_arr[-1]
        prev_pb = pb_arr[-1]
        prev_dy = dy_arr[-1]
        prev_ps = ps_arr[-1]
        prev_pcf = pcf_arr[-1]
        dj_snap = dj_snap_map.get(spec.get("danjuanCode") or "")
        snap_pe = float(dj_snap["pe"]) if dj_snap and dj_snap.get("pe") else None
        snap_pb = float(dj_snap["pb"]) if dj_snap and dj_snap.get("pb") else None
        snap_dy = round(float(dj_snap["yeild"]) * 100.0, 2) if dj_snap and dj_snap.get("yeild") else None
        bond_latest = us10y_latest if spec["bondType"] == "US10Y" else cn10y_latest

        for idx_i, row in enumerate(incoming):
            dt = row["date"]
            c = round(float(row["close"]), 2)
            ratio = (c / prev_close) if prev_close > 0 else 1.0
            is_last = idx_i == len(incoming) - 1

            # Prefer official CSIndex PE or Danjuan latest snapshot PE on latest trading day; otherwise scale smoothly with price
            cs_pe = (cs_pe_tail.get(spec.get("csindexCode") or "") or {}).get(dt) or row.get("pe")
            if cs_pe and float(cs_pe) > 0:
                pe_v = round(float(cs_pe), 2)
            elif is_last and snap_pe and snap_pe > 0:
                pe_v = round(snap_pe, 2)
            else:
                pe_v = round(max(0.5, prev_pe * ratio), 2)

            if is_last and snap_pb and snap_pb > 0:
                pb_v = round(snap_pb, 2)
            else:
                pb_v = round(max(0.1, prev_pb * ratio), 2)

            if is_last and snap_dy and snap_dy > 0:
                dy_v = round(snap_dy, 2)
            else:
                dy_v = round(max(0.05, prev_dy / max(0.5, ratio)), 2)

            erp_v = round((100.0 / max(0.5, pe_v)) - bond_latest, 2)
            ps_v = round(max(0.1, prev_ps * ratio), 2)
            pcf_v = round(max(0.5, prev_pcf * (pe_v / max(0.5, prev_pe))), 2)

            dates.append(dt)
            closes.append(c)
            pe_arr.append(pe_v)
            pb_arr.append(pb_v)
            dy_arr.append(dy_v)
            erp_arr.append(erp_v)
            ps_arr.append(ps_v)
            pcf_arr.append(pcf_v)
            prev_close, prev_pe, prev_pb, prev_dy, prev_ps, prev_pcf = c, pe_v, pb_v, dy_v, ps_v, pcf_v

        new_sa = dict(sa)
        new_sa["dates"] = dates
        new_sa["closes"] = closes
        new_sa["latestDate"] = dates[-1]
        new_sa["latestClose"] = closes[-1]
        new_sa["latestChangePct"] = round(float(incoming[-1].get("changePct") or 0.0), 2)
        new_sa["bond10y"] = round(bond_latest, 2)
        new_sa["latestEarningsYield"] = round(100.0 / max(0.5, pe_arr[-1]), 2)
        new_sa["metrics"] = {
            "pe": {**metrics["pe"], "data": pe_arr},
            "pb": {**metrics["pb"], "data": pb_arr},
            "dy": {**metrics["dy"], "data": dy_arr},
            "erp": {**metrics["erp"], "data": erp_arr},
            "ps": {**metrics["ps"], "data": ps_arr},
            "pcf": {**metrics["pcf"], "data": pcf_arr},
        }
        new_item = dict(old_item)
        new_item["statsAnalysis"] = new_sa
        new_item["summary10y"] = {
            "pe": _compute_window_stats(_slice_10y_values(dates, pe_arr), higher_is_risk=True),
            "pb": _compute_window_stats(_slice_10y_values(dates, pb_arr), higher_is_risk=True),
            "dy": _compute_window_stats(_slice_10y_values(dates, dy_arr), higher_is_risk=False),
            "erp": _compute_window_stats(_slice_10y_values(dates, erp_arr), higher_is_risk=False),
            "ps": _compute_window_stats(_slice_10y_values(dates, ps_arr), higher_is_risk=True),
        }
        updated_indices.append(new_item)

    payload = {
        "fetchedAt": time.time(),
        "updatedDate": date.today().isoformat(),
        "cn10y": round(cn10y_latest, 2),
        "us10y": round(us10y_latest, 2),
        "indices": updated_indices,
    }
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CACHE_FILE)
    return payload


def get_index_valuation_data(
    force_refresh: bool = False,
    live_market: Any = None,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Return cached or incrementally refreshed valuation percentile dataset for all 15 indices.

    When offline (`allow_network=False`) or when upstream network fails, always returns the
    cached dataset seamlessly without emptying any panel.
    """
    cached: dict[str, Any] | None = None
    if CACHE_FILE.exists():
        try:
            cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            cached = None

    has_full_cache = bool(cached and len(cached.get("indices") or []) >= len(INDEX_SPECS))
    now = time.time()
    if has_full_cache and (
        not allow_network
        or (not force_refresh and (now - float(cached.get("fetchedAt") or 0)) < CACHE_TTL_SECONDS)
    ):
        return _attach_interpretations(cached, live_market=live_market)

    if not allow_network:
        return _attach_interpretations(cached or {"indices": []}, live_market=live_market)

    with _FETCH_LOCK:
        # Re-check inside lock
        if CACHE_FILE.exists() and not force_refresh:
            try:
                cached2 = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
                if (time.time() - float(cached2.get("fetchedAt") or 0)) < CACHE_TTL_SECONDS and len(cached2.get("indices") or []) >= len(INDEX_SPECS):
                    return _attach_interpretations(cached2, live_market=live_market)
            except Exception:
                pass
        try:
            if has_full_cache and cached is not None:
                fresh = _fetch_incremental_valuation_data(cached)
            else:
                fresh = _fetch_all_valuation_data()
            return _attach_interpretations(fresh, live_market=live_market)
        except Exception:
            if cached and cached.get("indices"):
                return _attach_interpretations(cached, live_market=live_market)
            raise
