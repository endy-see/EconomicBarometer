"""Authoritative monthly Macro & Strategy module replicating the monthly report framework.

Official data sources:
1. 国家统计局官网 (www.stats.gov.cn/sj/zxfb/) — 全国规模以上工业企业利润月度公报
   - 利润总额当月同比 / 累计同比
   - 营业收入累计同比
   - 产成品存货名义同比
   - 产成品存货周转天数与应收账款平均回收期同比变化
   - 重点工业大类行业利润同比
2. 国家统计局 PPI (东方财富官方宏观数据库 RPT_ECONOMY_PPI)
   - 用于剔除价格因素估算实际营收增速与实际库存增速
3. 中证指数官网 (www.csindex.com.cn) & 腾讯财经 (web.ifzq.gtimg.cn)
   - 中证全指通信设备 (931160) 历史 PE、分位点、均值、±1标准差与指数点位
   - 中证电子 (930652) & 中证通信设备 (931160) 成交占比与相对强弱
   - 沪深300 (000300) vs 中证2000 (932000) 大小盘分化指标 (2020年至今分位数MA5)
   - 国证成长 (399370) vs 国证价值 (399371) 成长价值分化指标 (2020年至今分位数MA5)
   - 宽基指数月度截面表现与估值
4. 沪深交易所两融官方数据 (RPTA_RZRQ_LSHJ)
   - A股周度两融净流入时序
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import math
import re
import ssl
import subprocess
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CACHE_FILE = CACHE_DIR / "macro_strategy.json"
CACHE_TTL = 12 * 3600

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE
_CSINDEX_SEM = threading.Semaphore(2)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}

# Static historical reference study table (replicates image8.png)
TECH_REBOUND_STUDY_TABLE: dict[str, Any] = {
    "title": "表8 · 科技板块见顶4个月后6个月/12个月内出现反弹的概率与最大反弹幅度（历史样本参考）",
    "subtitle": "静态历史统计参考（55个历史高景气科技板块见顶回撤样本，用于辅助评估回撤后的赔率，不随月份变动）",
    "columns": [
        "样本分组",
        "6月内反弹>20%",
        "6月内反弹>30%",
        "6月内反弹>50%",
        "12月内反弹>20%",
        "12月内反弹>30%",
        "12月内反弹>50%",
        "6月最大反弹中位数",
        "12月最大反弹中位数",
    ],
    "rows": [
        ["光模块10个相似样本", "100%", "60%", "20%", "100%", "100%", "50%", "34.4%", "58.1%"],
        ["半导体10个相似样本", "100%", "80%", "40%", "100%", "100%", "70%", "39.1%", "67.5%"],
        ["55个全样本（汇总）", "87%", "64%", "40%", "96%", "91%", "60%", "36.0%", "59.6%"],
        ["其中：创新高", "96%", "76%", "52%", "100%", "100%", "76%", "50.2%", "72.9%"],
        ["其中：双顶未创新高", "83%", "56%", "22%", "94%", "94%", "44%", "31.3%", "46.0%"],
        ["其中：持续下行", "75%", "50%", "42%", "92%", "67%", "50%", "32.3%", "49.1%"],
        ["其中：第4个月末在前高70%以下", "100%", "93%", "64%", "100%", "93%", "64%", "54.5%", "57.9%"],
    ],
}

KEY_NBS_INDUSTRIES = [
    "计算机、通信和其他电子设备制造业",
    "有色金属冶炼和压延加工业",
    "煤炭开采和洗选业",
    "化学原料和化学制品制造业",
    "石油和天然气开采业",
    "通用设备制造业",
    "汽车制造业",
    "电气机械和器材制造业",
    "非金属矿物制品业",
    "黑色金属冶炼和压延加工业",
]


def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> str:
    hdrs = dict(_HEADERS)
    if headers:
        hdrs.update(headers)
    # CSIndex WAF intermittently tar-pits Python urllib HTTP/1.1; curl.exe uses HTTP/2 and succeeds reliably.
    if "csindex.com.cn" in url:
        cmd = ["curl.exe", "-sS", "-L", "-m", str(timeout)]
        for k, v in hdrs.items():
            cmd.extend(["-H", f"{k}: {v}"])
        cmd.append(url)
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout + 3)
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout.decode("utf-8", errors="ignore")
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, context=_SSL_CTX, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    return json.loads(_http_get(url, headers=headers, timeout=timeout))


def _fetch_nbs_bulletins(existing_by_url: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Fetch official NBS monthly industrial enterprise profit bulletins from www.stats.gov.cn."""
    existing_by_url = existing_by_url or {}

    def fetch_index(idx: int) -> list[tuple[str, str]]:
        url = (
            "https://www.stats.gov.cn/sj/zxfb/"
            if idx == 0
            else f"https://www.stats.gov.cn/sj/zxfb/index_{idx}.html"
        )
        try:
            html = _http_get(url, timeout=10)
            return re.findall(r'href="([^"]+)"[^>]*>([^<]*工业企业利润[^<]*)<', html)
        except Exception:
            return []

    seen: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for matches in pool.map(fetch_index, range(0, 26)):
            for href, title in matches:
                if href not in seen:
                    seen[href] = title.strip()

    def parse_one(item: tuple[str, str]) -> dict[str, Any] | None:
        href, title = item
        if href.startswith("./"):
            url = "https://www.stats.gov.cn/sj/zxfb/" + href[2:]
        elif href.startswith("/"):
            url = "https://www.stats.gov.cn" + href
        else:
            url = href

        if url in existing_by_url and existing_by_url[url].get("profit_cum") is not None:
            return existing_by_url[url]

        m_title = re.search(r"(\d{4})年(?:1[—\-~至](\d{1,2})月份|全国)", title)
        if not m_title:
            return None
        yr = int(m_title.group(1))
        mo = int(m_title.group(2)) if m_title.group(2) else 12
        ym = f"{yr:04d}-{mo:02d}"

        # Publication date from URL tYYYYMMDD_
        m_pub = re.search(r"t(\d{4})(\d{2})(\d{2})_", href)
        pub_date = f"{m_pub.group(1)}-{m_pub.group(2)}-{m_pub.group(3)}" if m_pub else f"{yr:04d}-{mo:02d}-27"

        try:
            html = _http_get(url, timeout=12)
        except Exception:
            return None

        soup = BeautifulSoup(html, "html.parser")
        box = soup.find(class_="txt-content") or soup.find(class_="TRS_Editor") or soup.body
        raw_text = box.get_text(" ", strip=True) if box else ""
        txt = re.sub(r"\s+", "", raw_text)

        def signed_pct(pattern: str) -> float | None:
            m = re.search(pattern, txt)
            if not m:
                return None
            word, val_s = m.group(1), m.group(2)
            val = float(val_s)
            return -val if word in ("下降", "减少", "回落") else val

        profit_cum = signed_pct(r"实现利润总额[\d.]+亿元，(?:同比|比上年)(增长|下降)([\d.]+)%")
        if profit_cum is None:
            profit_cum = signed_pct(r"工业企业利润(?:同比|比上年)?(增长|下降)([\d.]+)%")

        profit_m = signed_pct(rf"{mo}月份，规模以上工业企业(?:实现)?利润(?:总额)?(?:同比|比上年同期)?(增长|下降)([\d.]+)%")
        if profit_m is None:
            # Handle phrasing like "8月份，规模以上工业企业利润由7月份下降1.5%转为增长20.4%"
            m_turn = re.search(rf"{mo}月份，规模以上工业企业(?:实现)?利润[^。；]*?转为(增长|下降)([\d.]+)%", txt)
            if m_turn:
                v = float(m_turn.group(2))
                profit_m = -v if m_turn.group(1) == "下降" else v
        if profit_m is None and mo == 2:
            profit_m = profit_cum

        rev_cum = signed_pct(r"实现营业收入[\d.]+万亿元，(?:同比|比上年)(增长|下降)([\d.]+)%")
        inv_yoy = signed_pct(r"产成品存货[\d.]+万亿元，(?:同比|比上年末)?(增长|下降)([\d.]+)%")

        inv_days_m = re.search(r"产成品存货周转天数为([\d.]+)天，(?:同比|比上年末)(增加|减少|持平)([\d.]*)天?", txt)
        inv_days = float(inv_days_m.group(1)) if inv_days_m else None
        inv_days_chg: float | None = None
        if inv_days_m:
            if inv_days_m.group(2) == "持平":
                inv_days_chg = 0.0
            elif inv_days_m.group(3):
                v = float(inv_days_m.group(3))
                inv_days_chg = -v if inv_days_m.group(2) == "减少" else v

        ar_m = re.search(r"应收账款平均回收期为([\d.]+)天，(?:同比|比上年末)(增加|减少|持平)([\d.]*)天?", txt)
        ar_days = float(ar_m.group(1)) if ar_m else None
        ar_chg: float | None = None
        if ar_m:
            if ar_m.group(2) == "持平":
                ar_chg = 0.0
            elif ar_m.group(3):
                v = float(ar_m.group(3))
                ar_chg = -v if ar_m.group(2) == "减少" else v

        # Extract key industry cumulative profit YoY from Table 3 text
        industries: list[dict[str, Any]] = []
        for ind in KEY_NBS_INDUSTRIES:
            m_ind = re.search(
                re.escape(ind) + r"\s+[\d.]+\s+[-\d.]+\s+[\d.]+\s+[-\d.]+\s+[\d.]+\s+([-\d.]+)",
                raw_text,
            )
            if m_ind:
                try:
                    industries.append({"name": ind, "profit_yoy": float(m_ind.group(1))})
                except ValueError:
                    pass

        return {
            "ym": ym,
            "pub_date": pub_date,
            "title": title,
            "url": url,
            "profit_m": profit_m,
            "profit_cum": profit_cum,
            "rev_cum": rev_cum,
            "inv_yoy": inv_yoy,
            "inv_days": inv_days,
            "inv_days_chg": inv_days_chg,
            "ar_days": ar_days,
            "ar_chg": ar_chg,
            "industries": industries,
        }

    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = [r for r in pool.map(parse_one, seen.items()) if r]

    rows.sort(key=lambda x: x["ym"])
    return rows


def _fetch_ppi_monthly() -> dict[str, float]:
    """Fetch official NBS monthly PPI YoY (%) from Eastmoney Datacenter."""
    url = (
        "https://datacenter-web.eastmoney.com/api/data/v1/get"
        "?reportName=RPT_ECONOMY_PPI&columns=REPORT_DATE,BASE_SAME"
        "&pageNumber=1&pageSize=120&sortColumns=REPORT_DATE&sortTypes=-1"
    )
    try:
        res = _http_get_json(url, {"Referer": "https://data.eastmoney.com/"}, timeout=12)
        out: dict[str, float] = {}
        for row in (res.get("result") or {}).get("data") or []:
            d = str(row.get("REPORT_DATE") or "")[:7]
            val = row.get("BASE_SAME")
            if d and val is not None:
                out[d] = float(val)
        return out
    except Exception:
        return {}


def _fetch_rzrq_daily(page_size: int = 420) -> list[dict[str, Any]]:
    """Fetch official Shanghai+Shenzhen margin balance history (亿元) with retry."""
    url = (
        "https://datacenter-web.eastmoney.com/api/data/v1/get"
        f"?reportName=RPTA_RZRQ_LSHJ&columns=DIM_DATE,RZYE,RQYE,RZRQYE"
        f"&pageNumber=1&pageSize={page_size}&sortColumns=DIM_DATE&sortTypes=-1"
    )
    for attempt in range(3):
        try:
            res = _http_get_json(url, {"Referer": "https://data.eastmoney.com/"}, timeout=14)
            rows = []
            for r in (res.get("result") or {}).get("data") or []:
                d = str(r.get("DIM_DATE") or "")[:10]
                bal = r.get("RZRQYE")
                if d and bal is not None:
                    rows.append({"date": d, "balance_yi": round(float(bal) / 1e8, 2)})
            if rows:
                rows.sort(key=lambda x: x["date"])
                return rows
        except Exception:
            pass
        if attempt < 2:
            time.sleep(0.7 * (attempt + 1))
    return []


def _fetch_csindex_perf(
    code: str,
    start_date: str = "20200101",
    existing_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Fetch official CSIndex daily close, tradingValue (亿元), and PE (peg).

    Fetches in 1-year chunks (fast & reliable against CSIndex gateway timeouts)
    and merges incrementally with any previously cached historical years.
    """
    today = dt.date.today()
    start_year = int(start_date[:4])
    end_year = today.year

    by_date: dict[str, dict[str, Any]] = {r["date"]: r for r in (existing_rows or []) if r.get("date")}
    cached_years = {int(d[:4]) for d in by_date.keys()}

    for yr in range(start_year, end_year + 1):
        # Skip already-complete past years (always refresh current year)
        if yr < end_year and yr in cached_years:
            yr_count = sum(1 for d in by_date if d.startswith(f"{yr:04d}-"))
            if yr_count >= 180:
                continue
        s = f"{yr:04d}0101"
        e = today.strftime("%Y%m%d") if yr == end_year else f"{yr:04d}1231"
        url = (
            f"https://www.csindex.com.cn/csindex-home/perf/index-perf"
            f"?indexCode={code}&startDate={s}&endDate={e}"
        )
        for attempt in range(3):
            try:
                with _CSINDEX_SEM:
                    res = _http_get_json(url, {"Referer": "https://www.csindex.com.cn/"}, timeout=15)
                rows = res.get("data") or []
                if rows:
                    for r in rows:
                        td = str(r.get("tradeDate") or "")
                        if len(td) != 8 or r.get("close") is None:
                            continue
                        iso = f"{td[:4]}-{td[4:6]}-{td[6:8]}"
                        by_date[iso] = {
                            "date": iso,
                            "close": float(r["close"]),
                            "amount": float(r["tradingValue"]) if r.get("tradingValue") is not None else None,
                            "pe": float(r["peg"]) if r.get("peg") is not None else None,
                        }
                    break
            except Exception:
                pass
            if attempt < 2:
                time.sleep(0.6 * (attempt + 1))

    return [by_date[k] for k in sorted(by_date.keys())]


def _fetch_tencent_daily(sym: str, count: int = 1750) -> list[dict[str, Any]]:
    """Fetch official daily index close from Tencent Finance (e.g. sz399370, sz399371, sz399006)."""
    # Tencent fqkline caps ~640 bars per call; fetch in 2-3 chunks by year ranges from 2020
    today = dt.date.today()
    chunks = [
        ("2020-01-01", "2022-06-30"),
        ("2022-07-01", "2024-12-31"),
        ("2025-01-01", today.strftime("%Y-%m-%d")),
    ]
    by_date: dict[str, dict[str, Any]] = {}
    for s, e in chunks:
        url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,{s},{e},640,qfq"
        try:
            res = _http_get_json(url, {"Referer": "https://gu.qq.com/"}, timeout=12)
            node = (res.get("data") or {}).get(sym) or {}
            bars = node.get("qfqday") or node.get("day") or []
            for b in bars:
                if len(b) >= 5:
                    by_date[str(b[0])] = {"date": str(b[0]), "close": float(b[2])}
        except Exception:
            continue
    return [by_date[k] for k in sorted(by_date.keys())]


_REQUIRED_CSINDEX_SPECS: list[tuple[str, str]] = [
    ("931160", "20170101"),
    ("930652", "20200101"),
    ("000300", "20200101"),
    ("000510", "20240101"),
    ("932000", "20200101"),
    ("000905", "20240101"),
    ("000852", "20240101"),
    ("000688", "20240101"),
    ("000985", "20200101"),
]

_REQUIRED_TENCENT_SPECS: list[tuple[str, str]] = [
    ("399370", "sz399370"),
    ("399371", "sz399371"),
    ("399006", "sz399006"),
]


def _is_dataset_complete(data: dict[str, Any]) -> bool:
    if not data.get("nbs_rows") or not data.get("ppi_monthly") or not data.get("rzrq_daily"):
        return False
    cs = data.get("csindex") or {}
    tc = data.get("tencent") or {}
    if any(not cs.get(code) for code, _ in _REQUIRED_CSINDEX_SPECS):
        return False
    if any(not tc.get(code) for code, _ in _REQUIRED_TENCENT_SPECS):
        return False
    return True


def load_macro_strategy_dataset(force_refresh: bool = False, allow_network: bool = True) -> dict[str, Any]:
    """Load or refresh the complete authoritative dataset for Macro Strategy.

    Guarantees per-series fallback: a transient network failure on one series
    never wipes out previously cached non-empty data.
    """
    old: dict[str, Any] = {}
    if CACHE_FILE.exists():
        try:
            old = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            age = time.time() - CACHE_FILE.stat().st_mtime
            if not allow_network and old:
                return old
            if not force_refresh and age < CACHE_TTL and _is_dataset_complete(old):
                return old
        except Exception:
            old = {}
    if not allow_network:
        return old

    old_cs = old.get("csindex") or {}
    old_tc = old.get("tencent") or {}
    existing_nbs = {r["url"]: r for r in (old.get("nbs_rows") or []) if r.get("url")}

    # If not force_refresh and cache is fresh except for missing series, only fetch the missing ones
    only_missing = not force_refresh and bool(old) and (
        CACHE_FILE.exists() and (time.time() - CACHE_FILE.stat().st_mtime) < CACHE_TTL
    )

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_nbs = pool.submit(_fetch_nbs_bulletins, existing_nbs) if (not only_missing or not old.get("nbs_rows")) else None
        f_ppi = pool.submit(_fetch_ppi_monthly) if (not only_missing or not old.get("ppi_monthly")) else None
        f_rzrq = pool.submit(_fetch_rzrq_daily, 450) if (not only_missing or not old.get("rzrq_daily")) else None

        f_cs = {
            code: pool.submit(_fetch_csindex_perf, code, start, old_cs.get(code))
            for code, start in _REQUIRED_CSINDEX_SPECS
            if (not only_missing or not old_cs.get(code))
        }
        f_tc = {
            code: pool.submit(_fetch_tencent_daily, sym)
            for code, sym in _REQUIRED_TENCENT_SPECS
            if (not only_missing or not old_tc.get(code))
        }

        new_nbs = f_nbs.result() if f_nbs else None
        new_ppi = f_ppi.result() if f_ppi else None
        new_rzrq = f_rzrq.result() if f_rzrq else None

        merged_cs = dict(old_cs)
        for code, fut in f_cs.items():
            res = fut.result()
            if res:
                merged_cs[code] = res

        merged_tc = dict(old_tc)
        for code, fut in f_tc.items():
            res = fut.result()
            if res:
                merged_tc[code] = res

        dataset = {
            "fetched_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "nbs_rows": new_nbs if new_nbs else (old.get("nbs_rows") or []),
            "ppi_monthly": new_ppi if new_ppi else (old.get("ppi_monthly") or {}),
            "rzrq_daily": new_rzrq if new_rzrq else (old.get("rzrq_daily") or []),
            "csindex": merged_cs,
            "tencent": merged_tc,
        }

    CACHE_FILE.write_text(json.dumps(dataset, ensure_ascii=False), encoding="utf-8")
    return dataset


def _month_end_iso(year: int, month: int) -> str:
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-{last_day:02d}"


def _month_start_iso(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}-01"


def _compute_style_divergence(
    series_a: list[dict[str, Any]],
    series_b: list[dict[str, Any]],
    end_iso: str,
    window: int = 20,
) -> dict[str, Any]:
    """Compute 20-day return spread (A - B) expanding percentile rank since 2020, smoothed by MA5."""
    map_a = {r["date"]: r["close"] for r in series_a if r["date"] <= end_iso}
    map_b = {r["date"]: r["close"] for r in series_b if r["date"] <= end_iso}
    dates = sorted(set(map_a.keys()) & set(map_b.keys()))
    if len(dates) < window + 10:
        return {"dates": [], "values": [], "latest": None, "latest_date": ""}

    spreads: list[tuple[str, float]] = []
    for i in range(window, len(dates)):
        d = dates[i]
        d_prev = dates[i - window]
        ra = (map_a[d] / map_a[d_prev] - 1.0) * 100.0
        rb = (map_b[d] / map_b[d_prev] - 1.0) * 100.0
        spreads.append((d, ra - rb))

    # Full-sample percentile up to end_iso (matching "2020年至今分位数MA5")
    all_vals = [v for _, v in spreads]
    n = len(all_vals)
    pcts: list[tuple[str, float]] = []
    for d, v in spreads:
        rank = sum(1 for x in all_vals if x <= v) / n
        pcts.append((d, rank))

    # 5-day moving average
    out_dates: list[str] = []
    out_vals: list[float] = []
    for i in range(4, len(pcts)):
        ma5 = sum(pcts[j][1] for j in range(i - 4, i + 1)) / 5.0
        out_dates.append(pcts[i][0])
        out_vals.append(round(ma5, 3))

    month_prefix = end_iso[:7]
    month_vals = [v for d, v in zip(out_dates, out_vals) if d.startswith(month_prefix)]
    prev_vals = [v for d, v in zip(out_dates, out_vals) if d < f"{month_prefix}-01"]

    return {
        "dates": out_dates,
        "values": out_vals,
        "latest": out_vals[-1] if out_vals else None,
        "latest_date": out_dates[-1] if out_dates else "",
        "latest_spread": round(spreads[-1][1], 2) if spreads else None,
        "prev_month_latest": prev_vals[-1] if prev_vals else None,
        "month_min": min(month_vals) if month_vals else None,
        "month_max": max(month_vals) if month_vals else None,
    }


def _describe_single_style(
    div: dict[str, Any],
    *,
    name_a: str,
    name_b: str,
    index_a: str,
    index_b: str,
    year: int,
    month: int,
) -> dict[str, Any]:
    """Generate objective, restrained interpretation for a style divergence chart."""
    latest = div.get("latest")
    latest_date = div.get("latest_date") or f"{year}-{month:02d}"
    spread = div.get("latest_spread")
    prev_m = div.get("prev_month_latest")
    m_min = div.get("month_min")
    m_max = div.get("month_max")

    definition = (
        f"统计 {index_a} 减 {index_b} 近 20 个交易日收益差在 2020 年至今的历史分位数（5 日均线 MA5）。"
        f"越接近 1.0 表示{name_a}短期显著跑赢{name_b}；越接近 0.0 表示{name_b}显著占优；"
        "0.8 与 0.2 为历史极值参考线，0.5 为中性均衡线。"
    )

    if latest is None:
        return {
            "zone": "数据不足",
            "tone": "neutral",
            "definition": definition,
            "status": f"{year}年{month}月暂无足够历史样本计算分位数。",
            "implication": "需等待完整交易日样本后再做风格偏离度评估。",
        }

    delta_txt = ""
    if prev_m is not None:
        d_val = latest - prev_m
        delta_txt = f"，较上月末（{prev_m:.2f}）{'回升' if d_val > 0.005 else ('回落' if d_val < -0.005 else '基本持平')} {abs(d_val):.2f}"
    range_txt = f"，{month}月内运行区间 {m_min:.2f} ~ {m_max:.2f}" if (m_min is not None and m_max is not None) else ""
    spread_txt = f"（近 20 日{name_a}相对{name_b}收益差 {spread:+.2f}%）" if spread is not None else ""

    status = f"截至 {latest_date}，分位数 MA5 为 {latest:.2f}{spread_txt}{delta_txt}{range_txt}。"

    if latest <= 0.20:
        zone = f"{name_b}极端占优 · {name_a}处于历史极低分位"
        tone = "up"
        implication = (
            f"当前读数低于 0.20 极值线，反映近期{name_a}相对{name_b}已出现较充分回撤。"
            f"从历史统计规律看，极低分位往往对应{name_a}阶段性均值回归或弹性修复的较高赔率；"
            f"但需保持克制：极低分位本身不构成立刻反转的必然信号，若基本面或流动性继续压制，指标存在低位钝化可能。"
        )
    elif latest <= 0.35:
        zone = f"{name_b}占优 · {name_a}处于历史偏低区间"
        tone = "up"
        implication = (
            f"当前位于 0.20~0.35 偏低区间"
            + (f"（当月曾下探至 {m_min:.2f}）" if m_min is not None and m_min <= 0.20 else "")
            + f"，说明前期{name_a}相对弱势的极端分化正在边际缓和。"
            f"此时{name_a}具备一定赔率优势，但风格切换往往伴随反复，更适合在均衡配置框架内逢回调适度再平衡，而非单边重仓博弈。"
        )
    elif latest < 0.65:
        zone = f"{name_a}与{name_b}处于历史中性均衡区"
        tone = "neutral"
        implication = (
            f"当前位于 0.35~0.65 中性区间，{name_a}与{name_b}之间不存在明显的交易拥挤或极端超跌。"
            "该状态下单纯依靠风格均值回归获取超额收益的空间有限，市场主线通常回归行业景气度、盈利预期变化与政策催化。"
        )
    elif latest < 0.80:
        zone = f"{name_a}占优 · 处于历史偏高区间"
        tone = "down"
        implication = (
            f"当前位于 0.65~0.80 偏高区间，反映近期资金更偏好{name_a}。"
            f"短期动量仍偏强，但继续追高{name_a}的风险收益比边际下降，需关注{name_b}是否具备补涨或切换条件。"
        )
    else:
        zone = f"{name_a}极端占优 · 处于历史极高分位（拥挤预警）"
        tone = "down"
        implication = (
            f"当前读数高于 0.80 极值线，说明近期{name_a}相对{name_b}已积累显著超额收益，交易拥挤度偏高。"
            f"历史经验显示，该区间内{name_a}继续单边拉大差距的空间趋于受限，短期存在风格回吐或向{name_b}切换的可能；"
            f"但强趋势或避险环境下高位也可能维持一段时间，建议以控制回撤、逢高再平衡为主，不宜简单逆势猜测拐点。"
        )

    return {
        "zone": zone,
        "tone": tone,
        "definition": definition,
        "status": status,
        "implication": implication,
    }


def _build_style_interpretation(
    year: int,
    month: int,
    grow_val: dict[str, Any],
    size_div: dict[str, Any],
) -> dict[str, Any]:
    """Build detailed objective interpretations for Chart 9, Chart 10, and their joint reading."""
    gv_info = _describe_single_style(
        grow_val,
        name_a="成长风格",
        name_b="价值风格",
        index_a="国证成长(399370)",
        index_b="国证价值(399371)",
        year=year,
        month=month,
    )
    sz_info = _describe_single_style(
        size_div,
        name_a="大盘风格",
        name_b="小盘风格",
        index_a="沪深300(000300)",
        index_b="中证2000(932000)",
        year=year,
        month=month,
    )

    gv = grow_val.get("latest")
    sz = size_div.get("latest")
    if gv is not None and sz is not None:
        if gv <= 0.35 and sz >= 0.65:
            cross = (
                f"双图交叉印证：截至 {year}年{month}月，成长/价值分位偏低（{gv:.2f}）且大盘/小盘分位偏高（{sz:.2f}），"
                "表明近期市场结构明显偏向「大盘价值 / 红利防御」，而「小盘成长」相对承压。"
                "从赔率角度看，大盘价值短期拥挤度抬升、小盘成长相对位置偏低，后续若市场风险偏好企稳，风格存在向成长与中小盘扩散再平衡的可能；"
                "但在企业盈利全面改善得到验证前，维持「大盘价值底仓 + 成长弹性配置」的均衡结构更为稳健。"
            )
        elif gv >= 0.65 and sz <= 0.35:
            cross = (
                f"双图交叉印证：截至 {year}年{month}月，成长/价值分位偏高（{gv:.2f}）且大盘/小盘分位偏低（{sz:.2f}），"
                "表明近期市场明显偏向「小盘成长 / 高弹性主题」。"
                "该阶段赚钱效应通常较强，但需警惕交易拥挤后的高波动回撤，适当搭配大盘价值或低波资产有助于平滑组合波动。"
            )
        elif gv >= 0.65 and sz >= 0.65:
            cross = (
                f"双图交叉印证：截至 {year}年{month}月，成长/价值（{gv:.2f}）与大盘/小盘（{sz:.2f}）双双处于高位，"
                "表明资金集中于「大盘成长 / 核心龙头」，小盘与传统价值相对落后，需关注龙头估值消化与风格扩散节奏。"
            )
        elif gv <= 0.35 and sz <= 0.35:
            cross = (
                f"双图交叉印证：截至 {year}年{month}月，成长/价值（{gv:.2f}）与大盘/小盘（{sz:.2f}）双双处于低位，"
                "表明「小盘价值 / 微盘周期」相对占优，大盘成长相对滞涨，可留意核心资产估值修复机会。"
            )
        else:
            cross = (
                f"双图交叉印证：截至 {year}年{month}月，成长/价值分位为 {gv:.2f}、大盘/小盘分位为 {sz:.2f}，"
                "两项分化指标整体未同时处于极端对立状态，市场更多呈现结构性轮动，建议以行业景气度与估值性价比作为配置核心依据。"
            )
    else:
        cross = "当前风格分化数据样本尚不完整，建议结合其他月份观察。"

    return {
        "grow_val": gv_info,
        "size_div": sz_info,
        "cross": cross,
    }


def _compute_weekly_rzrq_flow(rzrq_daily: list[dict[str, Any]], end_iso: str) -> dict[str, Any]:
    """Aggregate daily official margin balance into weekly net inflow (亿元)."""
    rows = [r for r in rzrq_daily if r["date"] <= end_iso]
    if len(rows) < 6:
        return {"dates": [], "values": [], "latest_week": None, "prev_week": None, "ytd": None}

    # Group by ISO week, take last trading day of each week
    weekly_end: list[tuple[str, float]] = []
    cur_wk = None
    for r in rows:
        d_obj = dt.date.fromisoformat(r["date"])
        wk = (d_obj.isocalendar()[0], d_obj.isocalendar()[1])
        if wk != cur_wk:
            weekly_end.append((r["date"], r["balance_yi"]))
            cur_wk = wk
        else:
            weekly_end[-1] = (r["date"], r["balance_yi"])

    dates: list[str] = []
    flows: list[float] = []
    for i in range(1, len(weekly_end)):
        dates.append(weekly_end[i][0])
        flows.append(round(weekly_end[i][1] - weekly_end[i - 1][1], 2))

    # Keep last 45 weeks for visual clarity
    dates = dates[-45:]
    flows = flows[-45:]
    sel_year = end_iso[:4]
    ytd = round(sum(v for d, v in zip(dates, flows) if d.startswith(sel_year)), 1)
    return {
        "dates": dates,
        "values": flows,
        "latest_week": flows[-1] if flows else None,
        "prev_week": flows[-2] if len(flows) >= 2 else None,
        "ytd": ytd,
        "latest_balance": weekly_end[-1][1] if weekly_end else None,
    }


def _compute_sector_activity(
    elec: list[dict[str, Any]],
    comm: list[dict[str, Any]],
    all_a: list[dict[str, Any]],
    end_iso: str,
) -> dict[str, Any]:
    """Compute weekly turnover share (%) & weekly change (pp) for 电子 (930652) & 通信设备 (931160)."""
    m_elec = {r["date"]: r["amount"] for r in elec if r["date"] <= end_iso and r.get("amount")}
    m_comm = {r["date"]: r["amount"] for r in comm if r["date"] <= end_iso and r.get("amount")}
    m_all = {r["date"]: r["amount"] for r in all_a if r["date"] <= end_iso and r.get("amount")}
    dates = sorted(set(m_elec.keys()) & set(m_comm.keys()) & set(m_all.keys()))
    # Last ~11 months (or 240 trading days) aggregated by week
    dates = dates[-240:]
    wk_buckets: dict[tuple[int, int], list[str]] = {}
    for d in dates:
        iso = dt.date.fromisoformat(d).isocalendar()
        wk_buckets.setdefault((iso[0], iso[1]), []).append(d)

    wk_dates: list[str] = []
    elec_share: list[float] = []
    comm_share: list[float] = []
    for wk in sorted(wk_buckets.keys()):
        ds = wk_buckets[wk]
        tot_all = sum(m_all[d] for d in ds)
        if tot_all <= 0:
            continue
        wk_dates.append(ds[-1])
        elec_share.append(round(sum(m_elec[d] for d in ds) / tot_all * 100.0, 2))
        comm_share.append(round(sum(m_comm[d] for d in ds) / tot_all * 100.0, 2))

    elec_chg = [0.0] + [round(elec_share[i] - elec_share[i - 1], 2) for i in range(1, len(elec_share))]
    return {
        "dates": wk_dates,
        "elec_share": elec_share,
        "comm_share": comm_share,
        "elec_chg": elec_chg,
        "latest_elec": elec_share[-1] if elec_share else None,
        "latest_comm": comm_share[-1] if comm_share else None,
    }


def _compute_comm_pe_stats(comm: list[dict[str, Any]], end_iso: str) -> dict[str, Any]:
    """Compute historical PE-TTM series, percentile, mean, median, ±1 std, Z-score for 通信设备 (931160)."""
    rows = [r for r in comm if r["date"] <= end_iso and r.get("pe") is not None and r["pe"] > 0]
    if not rows:
        return {"dates": [], "pe": [], "close": [], "stats": {}}

    pes = [r["pe"] for r in rows]
    cur_pe = pes[-1]
    cur_close = rows[-1]["close"]
    n = len(pes)
    mean_pe = sum(pes) / n
    sorted_pe = sorted(pes)
    median_pe = sorted_pe[n // 2] if n % 2 == 1 else (sorted_pe[n // 2 - 1] + sorted_pe[n // 2]) / 2.0
    std_pe = math.sqrt(sum((x - mean_pe) ** 2 for x in pes) / n)
    pct = sum(1 for x in pes if x <= cur_pe) / n * 100.0
    z_score = (cur_pe - mean_pe) / std_pe if std_pe > 0 else 0.0

    # Downsample slightly if >900 daily points (keep every 2nd + last) for snappy rendering
    step = 2 if len(rows) > 900 else 1
    sampled = rows[::step]
    if sampled[-1]["date"] != rows[-1]["date"]:
        sampled.append(rows[-1])

    return {
        "dates": [r["date"] for r in sampled],
        "pe": [round(r["pe"], 2) for r in sampled],
        "close": [round(r["close"], 2) for r in sampled],
        "stats": {
            "latest_date": rows[-1]["date"],
            "current_pe": round(cur_pe, 2),
            "percentile": round(pct, 2),
            "median": round(median_pe, 2),
            "mean": round(mean_pe, 2),
            "max": round(max(pes), 2),
            "min": round(min(pes), 2),
            "std_plus1": round(mean_pe + std_pe, 2),
            "std_minus1": round(max(0.0, mean_pe - std_pe), 2),
            "z_score": round(z_score, 2),
            "close": round(cur_close, 2),
        },
    }


def _compute_broad_snapshot(dataset: dict[str, Any], year: int, month: int) -> list[dict[str, Any]]:
    """Compute monthly return, latest close, avg daily turnover (亿元), and PE for broad indices."""
    end_iso = _month_end_iso(year, month)
    start_iso = _month_start_iso(year, month)
    cs = dataset.get("csindex") or {}
    tc = dataset.get("tencent") or {}

    specs = [
        ("沪深300", "000300.SH", cs.get("000300") or []),
        ("中证A500", "000510.SH", cs.get("000510") or []),
        ("中证500", "000905.SH", cs.get("000905") or []),
        ("中证1000", "000852.SH", cs.get("000852") or []),
        ("中证2000", "932000.CSI", cs.get("932000") or []),
        ("科创50", "000688.SH", cs.get("000688") or []),
        ("创业板指", "399006.SZ", tc.get("399006") or []),
        ("中证全指", "000985.CSI", cs.get("000985") or []),
    ]
    out: list[dict[str, Any]] = []
    for name, code, rows in specs:
        sub = [r for r in rows if r["date"] <= end_iso]
        if not sub:
            continue
        cur = sub[-1]
        # Find last close strictly before this month for monthly return
        prev_rows = [r for r in sub if r["date"] < start_iso]
        m_rows = [r for r in sub if r["date"] >= start_iso]
        base_close = prev_rows[-1]["close"] if prev_rows else (m_rows[0]["close"] if m_rows else cur["close"])
        m_ret = round((cur["close"] / base_close - 1.0) * 100.0, 2) if base_close else 0.0
        amts = [r["amount"] for r in m_rows if r.get("amount")]
        avg_amt = round(sum(amts) / len(amts), 1) if amts else None
        out.append(
            {
                "name": name,
                "code": code,
                "close": round(cur["close"], 2),
                "month_ret": m_ret,
                "avg_amount_yi": avg_amt,
                "pe": round(cur["pe"], 2) if cur.get("pe") is not None else None,
            }
        )
    return out


def _determine_macro_quadrant(
    latest_nbs: dict[str, Any] | None,
    real_inv_latest: float | None,
    real_inv_prev: float | None,
    grow_val_pct: float | None,
    size_pct: float | None,
) -> dict[str, Any]:
    """Classify the current month into the 4-season macro asset clock (春夏秋冬)."""
    profit_m = latest_nbs.get("profit_m") if latest_nbs else None
    profit_cum = latest_nbs.get("profit_cum") if latest_nbs else None

    # Default classification grounded strictly in official profit & inventory momentum
    if profit_cum is not None and profit_cum >= 8.0 and (real_inv_latest or 0) > 3.0:
        if real_inv_prev is not None and real_inv_latest is not None and real_inv_latest < real_inv_prev:
            active = "spring"
            label = "春 · 弱复苏 / 结构性景气（补库动能边际放缓）"
            reason = (
                f"工业企业累计利润保持正增长（{profit_cum:+.1f}%），但剔除价格后的实际库存增速"
                f"由 {real_inv_prev:.1f}% 边际回落至 {real_inv_latest:.1f}%，盈利改善仍集中于少数高景气赛道，"
                "市场更易呈现结构性轮动而非全面普涨。"
            )
        else:
            active = "summer"
            label = "夏 · 强复苏 / 盈利与补库共振"
            reason = (
                f"工业企业累计利润同比 {profit_cum:+.1f}%，且实际库存增速回升至 {real_inv_latest:.1f}%，"
                "需求与盈利同步扩张，大盘成长、周期及制造业弹性占优。"
            )
    elif profit_cum is not None and profit_cum >= 0:
        active = "spring"
        label = "春 · 弱复苏（小盘科技成长与结构性机会占优）"
        reason = (
            f"工业企业累计利润温和修复（{profit_cum:+.1f}%），需求全面复苏尚待确认，"
            "小盘科技成长与高景气细分板块具备较高弹性，同时宜保留红利底仓平衡波动。"
        )
    elif profit_m is not None and profit_m < -5.0:
        active = "winter"
        label = "冬 · 强衰退压力（固收长债与高确定性防御占优）"
        reason = (
            f"工业企业当月利润同比 {profit_m:+.1f}%、累计 {profit_cum if profit_cum is not None else 0:+.1f}%，"
            "盈利承压阶段需提升利率债/红利防御权重，控制权益风险敞口。"
        )
    else:
        active = "autumn"
        label = "秋 · 弱衰退 / 存量博弈（大盘价值与红利低波占优）"
        reason = (
            "工业企业盈利增速处于低位震荡区间，基本面尚缺乏强复苏信号，"
            "大盘价值、红利低波及公用事业/银行等现金流资产具备相对防御优势。"
        )

    return {
        "active": active,
        "label": label,
        "reason": reason,
        "quadrants": [
            {
                "id": "spring",
                "season": "春",
                "regime": "弱复苏",
                "style": "小盘科技成长",
                "assets": "中证500、中证1000、中证2000；TMT、电子、芯片、生物医药",
            },
            {
                "id": "summer",
                "season": "夏",
                "regime": "强复苏",
                "style": "大盘成长",
                "assets": "沪深300、中证A500、双创、恒生科技；周期、消费、制造业、互联网",
            },
            {
                "id": "autumn",
                "season": "秋",
                "regime": "弱衰退",
                "style": "大盘价值",
                "assets": "中证红利、红利低波、上证指数；银行、公用事业、能源、电力",
            },
            {
                "id": "winter",
                "season": "冬",
                "regime": "强衰退",
                "style": "固收、长债",
                "assets": "10年期国债、30年期国债、高等级信用债",
            },
        ],
    }


def _build_monthly_commentary(
    year: int,
    month: int,
    latest_nbs: dict[str, Any] | None,
    prev_nbs: dict[str, Any] | None,
    ppi_val: float | None,
    real_rev: float | None,
    real_inv: float | None,
    prev_real_inv: float | None,
    comm_stats: dict[str, Any],
    grow_val: dict[str, Any],
    size_div: dict[str, Any],
    rzrq_flow: dict[str, Any],
    broad_snapshot: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate objective, data-grounded macro and strategy commentary for the selected YYYY-MM."""
    macro_paras: list[str] = []
    if latest_nbs:
        nbs_ym = latest_nbs["ym"]
        pm = latest_nbs.get("profit_m")
        pc = latest_nbs.get("profit_cum")
        rc = latest_nbs.get("rev_cum")
        inv = latest_nbs.get("inv_yoy")
        inv_d = latest_nbs.get("inv_days")
        inv_dc = latest_nbs.get("inv_days_chg")
        ar_d = latest_nbs.get("ar_days")
        ar_dc = latest_nbs.get("ar_chg")

        # Paragraph 1: Profit headline + MoM comparison
        p1 = f"截至 {year}年{month}月，最新发布的国家统计局口径为 {nbs_ym} 规模以上工业企业效益数据。"
        if pm is not None and pc is not None:
            diff_txt = ""
            if prev_nbs and prev_nbs.get("profit_m") is not None:
                diff = round(pm - prev_nbs["profit_m"], 1)
                diff_txt = f"，较上月（{prev_nbs['profit_m']:+.1f}%）{'提升' if diff >= 0 else '回落'} {abs(diff):.1f} 个百分点"
            p1 += f"当月利润同比 {pm:+.1f}%{diff_txt}，1—{int(nbs_ym[5:7])}月累计利润同比 {pc:+.1f}%。"
        macro_paras.append(p1)

        # Paragraph 2: Revenue nominal vs real (price vs volume) + industry divergence
        p2_parts: list[str] = []
        if rc is not None and ppi_val is not None and real_rev is not None:
            gap = round(rc - real_rev, 1)
            driver = "价格因素（PPI回升）贡献较明显，量增相对温和" if ppi_val > 0 else "受PPI偏弱拖累，实际量增韧性优于名义增速"
            p2_parts.append(
                f"收入端，累计营业收入同比 {rc:+.1f}%，同期 PPI 当月同比 {ppi_val:+.1f}%，"
                f"扣除价格因素后估算实际营收增速约 {real_rev:+.1f}%（名义与实际差值 {gap:+.1f} 个百分点），{driver}。"
            )
        inds = latest_nbs.get("industries") or []
        if inds:
            sorted_inds = sorted(inds, key=lambda x: x["profit_yoy"], reverse=True)
            top2 = "、".join(f"{x['name'].replace('制造业', '').replace('和洗选业', '').replace('和压延加工业', '')}（{x['profit_yoy']:+.1f}%）" for x in sorted_inds[:3])
            bot2 = "、".join(f"{x['name'].replace('制造业', '').replace('和压延加工业', '')}（{x['profit_yoy']:+.1f}%）" for x in sorted_inds[-2:])
            p2_parts.append(f"分行业看，盈利分化显著：拉动靠前的是 {top2}；承压明显的行业包括 {bot2}。")
        if p2_parts:
            macro_paras.append("".join(p2_parts))

        # Paragraph 3: Inventory cycle & working capital turnover
        p3_parts: list[str] = []
        if inv is not None:
            real_txt = ""
            if real_inv is not None:
                chg_txt = ""
                if prev_real_inv is not None:
                    d_inv = round(real_inv - prev_real_inv, 1)
                    chg_txt = f"（较上月{'加快' if d_inv > 0 else '放缓'} {abs(d_inv):.1f} 个百分点）"
                real_txt = f"，扣除 PPI 价格影响后实际库存增速约 {real_inv:+.1f}%{chg_txt}"
            p3_parts.append(f"库存端，产成品存货名义同比 {inv:+.1f}%{real_txt}。")
        if inv_d is not None and inv_dc is not None and ar_d is not None and ar_dc is not None:
            pressure = "周转天数与回款周期同比双双拉长，企业经营现金流与去化压力仍存" if (inv_dc > 0 and ar_dc > 0) else "企业周转效率边际企稳"
            p3_parts.append(
                f"周转方面，产成品存货周转天数 {inv_d:.1f} 天（同比 {inv_dc:+.1f} 天），"
                f"应收账款平均回收期 {ar_d:.1f} 天（同比 {ar_dc:+.1f} 天），{pressure}。"
            )
        if p3_parts:
            macro_paras.append("".join(p3_parts))
    else:
        macro_paras.append(f"所选月份（{year}年{month}月）暂无更早的国家统计局官网月度公报记录，可切换至 2024年11月及之后的月份查看完整官方工业企业数据。")

    # Strategy commentary
    strat_paras: list[str] = []
    hs300 = next((x for x in broad_snapshot if x["code"] == "000300.SH"), None)
    csi2000 = next((x for x in broad_snapshot if x["code"] == "932000.CSI"), None)
    star50 = next((x for x in broad_snapshot if x["code"] == "000688.SH"), None)
    if hs300 or csi2000:
        parts = []
        if hs300:
            parts.append(f"沪深300当月涨跌 {hs300['month_ret']:+.2f}%（收 {hs300['close']}）")
        if csi2000:
            parts.append(f"中证2000当月涨跌 {csi2000['month_ret']:+.2f}%")
        if star50:
            parts.append(f"科创50当月涨跌 {star50['month_ret']:+.2f}%")
        rz_txt = ""
        if rzrq_flow.get("latest_week") is not None:
            lw = rzrq_flow["latest_week"]
            rz_txt = f"；月末最新一周两融资金{'净流入' if lw >= 0 else '净流出'} {abs(lw):.1f} 亿元（余额 {rzrq_flow.get('latest_balance', 0):.0f} 亿元）。"
        strat_paras.append(f"{year}年{month}月宽基行情方面：{'，'.join(parts)}{rz_txt}")

    if comm_stats:
        pe = comm_stats.get("current_pe")
        pct = comm_stats.get("percentile")
        z = comm_stats.get("z_score")
        val_judgement = (
            "已回调至历史偏低分位区间，具备较高估值安全边际，但仍需跟踪业绩兑现度"
            if pct is not None and pct <= 35
            else ("处于历史中高分位区间，股价对远期盈利增长隐含较高预期，宜防范业绩证伪波动" if pct is not None and pct >= 65 else "处于历史中性区间，估值与盈利匹配度相对均衡")
        )
        strat_paras.append(
            f"科技估值方面，截至 {comm_stats.get('latest_date')}，中证全指通信设备（931160）市盈率为 {pe} 倍，"
            f"处于 2017 年以来 {pct}% 历史分位（中位数 {comm_stats.get('median')} 倍，Z分数 {z:+.2f}），{val_judgement}。"
        )

    gv_latest = grow_val.get("latest")
    sz_latest = size_div.get("latest")
    if gv_latest is not None or sz_latest is not None:
        gv_txt = (
            f"成长价值分化分位数（MA5）为 {gv_latest:.2f}（{'成长相对价值处于极端低位，存在均值回归与反弹赔率' if gv_latest <= 0.2 else ('成长显著占优且趋于拥挤，注意防回撤' if gv_latest >= 0.8 else '成长与价值相对均衡')}）"
            if gv_latest is not None else ""
        )
        sz_txt = (
            f"大小盘分化分位数（MA5）为 {sz_latest:.2f}（{'大盘相对小盘占优处于高位，小盘弹性后续有望修复' if sz_latest >= 0.8 else ('小盘相对大盘占优处于高位，留意大盘价值补涨' if sz_latest <= 0.2 else '大小盘风格相对均衡')}）"
            if sz_latest is not None else ""
        )
        strat_paras.append(
            f"风格结构方面：{'；'.join(x for x in (gv_txt, sz_txt) if x)}。"
            "配置上宜坚持均衡分散与赔率再平衡，不单押单一风格或赛道，控制回撤以应对市场波动。"
        )

    return {
        "macro_paragraphs": macro_paras,
        "strategy_paragraphs": strat_paras,
        "disclaimer": "提示：以上图表全部基于国家统计局、中证指数官网及交易所公开权威数据自动计算与复现，仅供宏观与市场研究参考，不构成任何投资建议。",
    }


def build_macro_strategy_detail(
    year: int | None = None,
    month: int | None = None,
    force_refresh: bool = False,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Build full Macro Strategy payload sliced strictly to the selected (year, month)."""
    dataset = load_macro_strategy_dataset(force_refresh=force_refresh, allow_network=allow_network)
    nbs_rows: list[dict[str, Any]] = dataset.get("nbs_rows") or []
    ppi_map: dict[str, float] = dataset.get("ppi_monthly") or {}
    cs = dataset.get("csindex") or {}
    tc = dataset.get("tencent") or {}
    rzrq_daily: list[dict[str, Any]] = dataset.get("rzrq_daily") or []

    # Build available years & months from market data (2024-01 through latest trading date)
    ref_dates = [r["date"] for r in (cs.get("000300") or [])]
    latest_mkt_date = ref_dates[-1] if ref_dates else dt.date.today().strftime("%Y-%m-%d")
    max_year = int(latest_mkt_date[:4])
    max_month = int(latest_mkt_date[5:7])
    min_year = 2024

    available_years = list(range(max_year, min_year - 1, -1))
    months_by_year: dict[str, list[int]] = {}
    for y in available_years:
        if y == max_year:
            months_by_year[str(y)] = list(range(1, max_month + 1))
        else:
            months_by_year[str(y)] = list(range(1, 13))

    # Default to latest complete or current report month (e.g., if latest is Dec 2026, default 2026-11 or 2026-12)
    sel_year = year if year in available_years else max_year
    valid_months = months_by_year.get(str(sel_year), [1])
    if month in valid_months:
        sel_month = month
    else:
        sel_month = valid_months[-1]

    end_iso = _month_end_iso(sel_year, sel_month)

    # Filter NBS bulletins published on or before end_iso (so selecting 2026-11 includes 2026-10 NBS published 2026-11-27!)
    nbs_sliced = [r for r in nbs_rows if r["pub_date"] <= end_iso]
    # Also fallback: include any ym strictly < sel_ym if pub_date wasn't parsed
    if not nbs_sliced:
        sel_ym = f"{sel_year:04d}-{sel_month:02d}"
        nbs_sliced = [r for r in nbs_rows if r["ym"] <= sel_ym]

    # Build Macro Charts 1..4 series
    nbs_dates = [r["ym"] for r in nbs_sliced]
    profit_m_series = [r["profit_m"] for r in nbs_sliced]
    profit_cum_series = [r["profit_cum"] for r in nbs_sliced]

    rev_nom_series: list[float | None] = []
    rev_real_series: list[float | None] = []
    ppi_series: list[float | None] = []
    inv_nom_series: list[float | None] = []
    inv_real_series: list[float | None] = []
    inv_days_chg_series: list[float | None] = []
    ar_chg_series: list[float | None] = []

    for r in nbs_sliced:
        ppi = ppi_map.get(r["ym"])
        ppi_series.append(round(ppi, 2) if ppi is not None else None)
        rev = r.get("rev_cum")
        rev_nom_series.append(rev)
        rev_real_series.append(round(rev - ppi, 2) if (rev is not None and ppi is not None) else None)
        inv = r.get("inv_yoy")
        inv_nom_series.append(inv)
        inv_real_series.append(round(inv - ppi, 2) if (inv is not None and ppi is not None) else None)
        inv_days_chg_series.append(r.get("inv_days_chg"))
        ar_chg_series.append(r.get("ar_chg"))

    latest_nbs = nbs_sliced[-1] if nbs_sliced else None
    prev_nbs = nbs_sliced[-2] if len(nbs_sliced) >= 2 else None
    latest_ppi = ppi_series[-1] if ppi_series else None
    latest_real_rev = rev_real_series[-1] if rev_real_series else None
    latest_real_inv = inv_real_series[-1] if inv_real_series else None
    prev_real_inv = inv_real_series[-2] if len(inv_real_inv_list := [x for x in inv_real_series if x is not None]) >= 2 else None
    if len(inv_real_series) >= 2:
        prev_real_inv = inv_real_series[-2]

    # Strategy calculations sliced to end_iso
    sector_activity = _compute_sector_activity(
        cs.get("930652") or [],
        cs.get("931160") or [],
        cs.get("000985") or [],
        end_iso,
    )
    rzrq_flow = _compute_weekly_rzrq_flow(rzrq_daily, end_iso)
    broad_snapshot = _compute_broad_snapshot(dataset, sel_year, sel_month)
    comm_pe = _compute_comm_pe_stats(cs.get("931160") or [], end_iso)
    grow_val = _compute_style_divergence(tc.get("399370") or [], tc.get("399371") or [], end_iso)
    size_div = _compute_style_divergence(cs.get("000300") or [], cs.get("932000") or [], end_iso)
    style_interpretation = _build_style_interpretation(sel_year, sel_month, grow_val, size_div)
    clock = _determine_macro_quadrant(
        latest_nbs,
        latest_real_inv,
        prev_real_inv,
        grow_val.get("latest"),
        size_div.get("latest"),
    )
    commentary = _build_monthly_commentary(
        sel_year,
        sel_month,
        latest_nbs,
        prev_nbs,
        latest_ppi,
        latest_real_rev,
        latest_real_inv,
        prev_real_inv,
        comm_pe.get("stats") or {},
        grow_val,
        size_div,
        rzrq_flow,
        broad_snapshot,
    )

    # Top KPI summary metrics
    kpis = [
        {
            "label": f"工业利润当月同比 ({latest_nbs['ym'] if latest_nbs else '--'})",
            "value": f"{latest_nbs['profit_m']:+.1f}%" if (latest_nbs and latest_nbs.get("profit_m") is not None) else "--",
            "sub": f"累计同比 {latest_nbs['profit_cum']:+.1f}%" if (latest_nbs and latest_nbs.get("profit_cum") is not None) else "国家统计局",
            "tone": "up" if (latest_nbs and (latest_nbs.get("profit_m") or 0) > 0) else "down",
        },
        {
            "label": "产成品实际库存增速",
            "value": f"{latest_real_inv:+.1f}%" if latest_real_inv is not None else "--",
            "sub": f"名义 {latest_nbs['inv_yoy']:+.1f}% / PPI {latest_ppi:+.1f}%" if (latest_nbs and latest_nbs.get("inv_yoy") is not None and latest_ppi is not None) else "名义 - PPI",
            "tone": "neutral",
        },
        {
            "label": "通信设备 PE / 历史分位",
            "value": f"{comm_pe['stats'].get('current_pe', '--')}x",
            "sub": f"2017年至今分位 {comm_pe['stats'].get('percentile', '--')}%",
            "tone": "up" if (comm_pe["stats"].get("percentile") or 50) <= 35 else ("down" if (comm_pe["stats"].get("percentile") or 50) >= 75 else "neutral"),
        },
        {
            "label": "成长/价值 分位(MA5)",
            "value": f"{grow_val['latest']:.2f}" if grow_val.get("latest") is not None else "--",
            "sub": "国证成长(399370) - 国证价值(399371)",
            "tone": "up" if (grow_val.get("latest") or 0.5) <= 0.2 else "neutral",
        },
        {
            "label": "大小盘 分位(MA5)",
            "value": f"{size_div['latest']:.2f}" if size_div.get("latest") is not None else "--",
            "sub": "沪深300(000300) - 中证2000(932000)",
            "tone": "neutral",
        },
    ]

    return {
        "id": "macro-strategy",
        "kind": "macro-strategy",
        "isMacroStrategy": True,
        "supportsRange": False,
        "domain": "macro",
        "domainLabel": "宏观",
        "category": "indicators",
        "categoryLabel": "宏观指标",
        "title": f"宏观策略 · {sel_year}年{sel_month}月复盘",
        "subtitle": "复现月度宏观工业企业盈利库存周期与策略资金/估值/风格分化全套官方指标，支持按年份与月份回溯历史数据及当月行情解读。",
        "dataSourceNote": f"权威来源：国家统计局官网 / 中证指数官网 / 沪深交易所 · 更新于 {dataset.get('fetched_at', '')}",
        "name": "宏观策略",
        "code": f"{sel_year}-{sel_month:02d}",
        "badge": f"{sel_year}-{sel_month:02d}",
        "updatedAt": f"数据更新：{dataset.get('fetched_at', '')} · 权威来源：国家统计局官网 / 中证指数官网 / 沪深交易所",
        "selector": {
            "year": sel_year,
            "month": sel_month,
            "available_years": available_years,
            "months_by_year": months_by_year,
            "nbs_latest_ym": latest_nbs["ym"] if latest_nbs else "--",
            "nbs_pub_date": latest_nbs["pub_date"] if latest_nbs else "--",
            "nbs_url": latest_nbs["url"] if latest_nbs else "",
            "nbs_title": latest_nbs["title"] if latest_nbs else "",
        },
        "kpis": kpis,
        "macro": {
            "charts": [
                {
                    "id": "ms-profit",
                    "title": "图1 · 工业企业利润总额同比增速（当月同比 vs 累计同比）",
                    "subtitle": "来源：中华人民共和国国家统计局官网（www.stats.gov.cn）月度公报",
                    "unit": "%",
                    "dates": nbs_dates,
                    "series": [
                        {"name": "利润总额：当月同比(%)", "data": profit_m_series, "color": "#d94f3d", "width": 2.4},
                        {"name": "利润总额：累计同比(%)", "data": profit_cum_series, "color": "#2563eb", "width": 2.0},
                    ],
                    "zeroLine": True,
                },
                {
                    "id": "ms-revenue",
                    "title": "图2 · 工业企业营收名义增速 vs 实际增速估算（扣除PPI）",
                    "subtitle": "来源：国家统计局营业收入累计同比 & PPI当月同比（实际增速 ≈ 名义营收同比 − PPI）",
                    "unit": "%",
                    "dates": nbs_dates,
                    "series": [
                        {"name": "营业收入：累计同比(%)", "data": rev_nom_series, "color": "#1d4ed8", "width": 2.2},
                        {"name": "估算实际营收增速(%)", "data": rev_real_series, "color": "#d97706", "width": 2.2},
                        {"name": "PPI当月同比(%)", "data": ppi_series, "color": "#94a3b8", "width": 1.5, "dashed": True},
                    ],
                    "zeroLine": True,
                },
                {
                    "id": "ms-inventory",
                    "title": "图3 · 工业企业产成品存货名义同比 vs 实际库存增速",
                    "subtitle": "来源：国家统计局产成品存货同比 & PPI（实际库存增速 ≈ 名义库存同比 − PPI）",
                    "unit": "%",
                    "dates": nbs_dates,
                    "series": [
                        {"name": "产成品存货：名义同比(%)", "data": inv_nom_series, "color": "#2563eb", "width": 2.2},
                        {"name": "实际库存增速估算(%)", "data": inv_real_series, "color": "#dc2626", "width": 2.4},
                    ],
                    "zeroLine": True,
                },
                {
                    "id": "ms-turnover",
                    "title": "图4 · 工业企业存货周转天数与应收账款回收期同比变化",
                    "subtitle": "来源：国家统计局月度公报（正值表示周转天数/回款周期拉长，经营压力增加）",
                    "unit": "天",
                    "dates": nbs_dates,
                    "series": [
                        {"name": "产成品存货周转天数：同比变化(天)", "data": inv_days_chg_series, "color": "#ea580c", "width": 2.2},
                        {"name": "应收账款平均回收期：同比变化(天)", "data": ar_chg_series, "color": "#0284c7", "width": 2.2},
                    ],
                    "zeroLine": True,
                },
            ],
            "industries": latest_nbs.get("industries", []) if latest_nbs else [],
            "paragraphs": commentary["macro_paragraphs"],
        },
        "strategy": {
            "sector_activity": sector_activity,
            "broad_snapshot": broad_snapshot,
            "rzrq_flow": rzrq_flow,
            "comm_pe": comm_pe,
            "rebound_study": TECH_REBOUND_STUDY_TABLE,
            "grow_val": grow_val,
            "size_div": size_div,
            "style_interpretation": style_interpretation,
            "clock": clock,
            "paragraphs": commentary["strategy_paragraphs"],
        },
        "disclaimer": commentary["disclaimer"],
    }
