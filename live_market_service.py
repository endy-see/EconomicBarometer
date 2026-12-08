"""Unified authoritative live market & macro data service for Finance Fabric.

Data sources (all official or authoritative public financial data endpoints):
1. 中证指数有限公司官网 (csindex.com.cn)
   - Macro indices: 000001 (上证指数), 000300 (沪深300), 000688 (科创50)
   - Industry indices: H30184 (半导体), 399808 (新能源), 930713 (人工智能),
     000991 (医药), 931494 (消费电子), 399986 (银行)
2. 腾讯财经行情接口 (web.ifzq.gtimg.cn)
   - Non-CSI indices: sz399006 (创业板指), hkHSI (恒生指数), us.IXIC (纳斯达克综合)
   - User stock holdings (A-share / HK / US) & ETF fallback
3. 天天基金网官方净值 (fund.eastmoney.com/pingzhongdata/{code}.js)
   - Official daily unit NAV & daily return for open-end funds
4. 东方财富数据中心官方数据库 (datacenter-web.eastmoney.com)
   - 沪深北交易所两融历史汇总 (RPTA_RZRQ_LSHJ)
   - 国家统计局 CPI / PPI / PMI (RPT_ECONOMY_CPI, RPT_ECONOMY_PPI, RPT_ECONOMY_PMI)
   - 中国人民银行 M2 / M1 / LPR (RPT_ECONOMY_CURRENCY_SUPPLY, RPTA_WEB_RATE)
   - 中债估值中心国债收益率曲线 (RPTA_WEB_TREASURYYIELD)

All responses are cached locally in `data/live_market_cache.json` (6-hour TTL) and
can be force-refreshed concurrently via `refresh_live_market_cache()`.
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from urllib import request as urllib_request

CACHE_TTL_SECONDS = 6 * 3600
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
CST = timezone(timedelta(hours=8))

# CSIndex codes fetched for Macro (non-pro) + Micro Industries
CSINDEX_EXTRA_CODES: dict[str, str] = {
    "000001": "上证指数",
    "000300": "沪深300",
    "000688": "科创50",
    "H30184": "中证全指半导体",
    "399808": "中证新能源",
    "930713": "中证人工智能",
    "000991": "中证全指医药",
    "931494": "中证消费电子",
    "399986": "中证银行",
}

TENCENT_INDEX_SYMBOLS: dict[str, str] = {
    "chinext": "sz399006",
    "hsi": "hkHSI",
    "ixic": "us.IXIC",
}


def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> str:
    hdrs = {"User-Agent": UA}
    if headers:
        hdrs.update(headers)
    req = urllib_request.Request(url, headers=hdrs)
    with urllib_request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _fmt_iso_date(raw: str) -> str:
    s = str(raw or "").strip()
    if len(s) >= 10 and s[4] == "-":
        return s[:10]
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s


def fetch_csindex_recent(index_code: str, start_date: str = "20200101", end_date: str = "20301231") -> list[dict[str, Any]]:
    """Fetch official daily history from 中证指数官网 (csindex.com.cn)."""
    url = (
        f"https://www.csindex.com.cn/csindex-home/perf/index-perf"
        f"?indexCode={index_code}&startDate={start_date}&endDate={end_date}"
    )
    payload = json.loads(
        _http_get(url, headers={"Referer": "https://www.csindex.com.cn/", "Accept": "application/json"}, timeout=18)
    )
    rows = payload.get("data") or []
    out: list[dict[str, Any]] = []
    for r in rows:
        close = r.get("close")
        if close is None:
            continue
        c = round(float(close), 2)
        o = round(float(r["open"]), 2) if r.get("open") is not None else c
        h = round(float(r["high"]), 2) if r.get("high") is not None else max(o, c)
        l = round(float(r["low"]), 2) if r.get("low") is not None else min(o, c)
        out.append({
            "date": _fmt_iso_date(r["tradeDate"]),
            "open": o,
            "close": c,
            "high": max(h, o, c),
            "low": min(l, o, c),
            "change": round(float(r["change"]), 2) if r.get("change") is not None else 0.0,
            "changePct": round(float(r["changePct"]), 2) if r.get("changePct") is not None else 0.0,
            "vol": float(r.get("tradingVol") or 0.0),
            "val": round(float(r.get("tradingValue") or 0.0), 2),
            "pe": round(float(r["peg"]), 2) if r.get("peg") is not None else None,
        })
    out.sort(key=lambda x: x["date"])
    return out


def to_tencent_symbol(code: str) -> str | None:
    """Convert Finance Fabric stock/index/ETF code (e.g. 600519.SH, 00700.HK, AAPL.US) to Tencent symbol."""
    c = code.strip().upper()
    if not c:
        return None
    if c.endswith(".SH"):
        return f"sh{c[:-3]}"
    if c.endswith(".SZ"):
        return f"sz{c[:-3]}"
    if c.endswith(".BJ"):
        return f"bj{c[:-3]}"
    if c.endswith(".HK"):
        ticker = c[:-3]
        if ticker.isdigit():
            ticker = ticker.zfill(5)
        return f"hk{ticker}"
    if c.endswith(".US"):
        ticker = c[:-3]
        if ticker == "IXIC":
            return "us.IXIC"
        return f"us{ticker}"
    # Bare 6-digit A-share / ETF code
    if len(c) == 6 and c.isdigit():
        if c.startswith(("6", "5", "9")):
            return f"sh{c}"
        return f"sz{c}"
    return None


def fetch_tencent_kline(symbol: str, freq: str = "day", count: int = 640) -> list[dict[str, Any]]:
    """Fetch real OHLCV (前复权 for stocks/ETFs) from Tencent Finance for day/week/month."""
    norm_freq = freq if freq in ("day", "week", "month") else "day"
    endpoint = "hkfqkline" if (symbol.startswith("hk") and symbol[2:].isdigit()) else "fqkline"
    url = f"https://web.ifzq.gtimg.cn/appstock/app/{endpoint}/get?param={symbol},{norm_freq},,,{count},qfq"
    payload = json.loads(_http_get(url, timeout=12))
    sym_data = (payload.get("data") or {}).get(symbol) or {}
    raw_rows = sym_data.get(f"qfq{norm_freq}") or sym_data.get(norm_freq) or []
    out: list[dict[str, Any]] = []
    prev_close: float | None = None
    for r in raw_rows:
        if not isinstance(r, list) or len(r) < 5:
            continue
        dt = _fmt_iso_date(str(r[0]))
        try:
            o = float(r[1])
            c = float(r[2])
            h = float(r[3])
            l = float(r[4])
            vol = float(r[5]) if len(r) > 5 and r[5] not in (None, "") else 0.0
        except (TypeError, ValueError):
            continue
        chg = round(c - prev_close, 4) if prev_close else 0.0
        chg_pct = round(((c - prev_close) / prev_close) * 100.0, 2) if prev_close else 0.0
        prev_close = c
        out.append({
            "date": dt,
            "open": round(o, 4 if c < 10 else 2),
            "close": round(c, 4 if c < 10 else 2),
            "high": round(h, 4 if c < 10 else 2),
            "low": round(l, 4 if c < 10 else 2),
            "change": round(chg, 4 if c < 10 else 2),
            "changePct": chg_pct,
            "vol": round(vol, 2),
        })
    out.sort(key=lambda x: x["date"])
    return out


def fetch_tencent_daily(symbol: str, count: int = 320) -> list[dict[str, Any]]:
    """Fetch real daily OHLCV (前复权 for stocks/ETFs) from Tencent Finance."""
    return fetch_tencent_kline(symbol, freq="day", count=count)


def fetch_tiantian_fund_nav(code: str, max_points: int = 360) -> list[dict[str, Any]]:
    """Fetch official daily unit NAV history from 天天基金网 (fund.eastmoney.com)."""
    clean = re.sub(r"\D", "", code.strip())
    if len(clean) != 6:
        return []
    url = f"https://fund.eastmoney.com/pingzhongdata/{clean}.js"
    txt = _http_get(url, headers={"Referer": "https://fund.eastmoney.com/"}, timeout=12)
    m = re.search(r"var\s+Data_netWorthTrend\s*=\s*(\[.*?\]);", txt, re.S)
    if not m:
        return []
    arr = json.loads(m.group(1))
    if not isinstance(arr, list) or not arr:
        return []
    out: list[dict[str, Any]] = []
    for item in arr[-max_points:]:
        ts_ms = item.get("x")
        nav = item.get("y")
        if ts_ms is None or nav is None:
            continue
        dt = datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=CST).strftime("%Y-%m-%d")
        eq_ret = item.get("equityReturn")
        out.append({
            "date": dt,
            "nav": round(float(nav), 4),
            "changePct": round(float(eq_ret), 2) if eq_ret not in (None, "") else 0.0,
        })
    return out


def _fetch_eastmoney_report(report_name: str, sort_col: str, page_size: int = 260) -> list[dict[str, Any]]:
    url = (
        f"https://datacenter-web.eastmoney.com/api/data/v1/get"
        f"?reportName={report_name}&columns=ALL&pageSize={page_size}"
        f"&sortColumns={sort_col}&sortTypes=-1"
    )
    payload = json.loads(_http_get(url, timeout=15))
    return (payload.get("result") or {}).get("data") or []


def fetch_margin_history(page_size: int = 260) -> list[dict[str, Any]]:
    """Fetch official A-share margin trading history (沪深北两融汇总)."""
    rows = _fetch_eastmoney_report("RPTA_RZRQ_LSHJ", "DIM_DATE", page_size=page_size)
    out: list[dict[str, Any]] = []
    for r in rows:
        dt = _fmt_iso_date(r.get("DIM_DATE", ""))
        rzrq = r.get("RZRQYE")
        rzye = r.get("RZYE")
        rqye = r.get("RQYE")
        if not dt or rzrq is None or rzye is None:
            continue
        ltsz = float(r.get("LTSZ") or 0.0)
        rzrq_yi = round(float(rzrq) / 1e8, 2)
        rzye_yi = round(float(rzye) / 1e8, 2)
        rqye_yi = round(float(rqye or 0.0) / 1e8, 2)
        rzjme_yi = round(float(r.get("RZJME") or 0.0) / 1e8, 2)
        ratio_pct = round((float(rzrq) / ltsz) * 100.0, 2) if ltsz > 0 else round(float(r.get("RZYEZB") or 0.0), 2)
        out.append({
            "date": dt,
            "rzrq": rzrq_yi,
            "rzye": rzye_yi,
            "rqye": rqye_yi,
            "rzjme": rzjme_yi,
            "ratio": ratio_pct,
        })
    out.sort(key=lambda x: x["date"])
    return out


def fetch_macro_indicators() -> dict[str, Any]:
    """Fetch official monthly/daily China macro series from Eastmoney datacenter."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_cpi = pool.submit(_fetch_eastmoney_report, "RPT_ECONOMY_CPI", "REPORT_DATE", 48)
        f_ppi = pool.submit(_fetch_eastmoney_report, "RPT_ECONOMY_PPI", "REPORT_DATE", 48)
        f_pmi = pool.submit(_fetch_eastmoney_report, "RPT_ECONOMY_PMI", "REPORT_DATE", 48)
        f_m2 = pool.submit(_fetch_eastmoney_report, "RPT_ECONOMY_CURRENCY_SUPPLY", "REPORT_DATE", 48)
        f_bond = pool.submit(_fetch_eastmoney_report, "RPTA_WEB_TREASURYYIELD", "SOLAR_DATE", 260)
        f_lpr = pool.submit(_fetch_eastmoney_report, "RPTA_WEB_RATE", "TRADE_DATE", 48)

        cpi_rows = f_cpi.result()
        ppi_rows = f_ppi.result()
        pmi_rows = f_pmi.result()
        m2_rows = f_m2.result()
        bond_rows = f_bond.result()
        lpr_rows = f_lpr.result()

    # CPI / PPI aligned by YYYY-MM
    ppi_map = {
        _fmt_iso_date(r.get("REPORT_DATE", ""))[:7]: round(float(r["BASE_SAME"]), 2)
        for r in ppi_rows
        if r.get("REPORT_DATE") and r.get("BASE_SAME") is not None
    }
    cpi_ppi: list[dict[str, Any]] = []
    for r in cpi_rows:
        ym = _fmt_iso_date(r.get("REPORT_DATE", ""))[:7]
        if ym and r.get("NATIONAL_SAME") is not None and ym in ppi_map:
            cpi_ppi.append({
                "date": ym,
                "cpi": round(float(r["NATIONAL_SAME"]), 2),
                "ppi": ppi_map[ym],
            })
    cpi_ppi.sort(key=lambda x: x["date"])

    # PMI
    pmi: list[dict[str, Any]] = []
    for r in pmi_rows:
        ym = _fmt_iso_date(r.get("REPORT_DATE", ""))[:7]
        if ym and r.get("MAKE_INDEX") is not None and r.get("NMAKE_INDEX") is not None:
            pmi.append({
                "date": ym,
                "mfg": round(float(r["MAKE_INDEX"]), 2),
                "nonMfg": round(float(r["NMAKE_INDEX"]), 2),
            })
    pmi.sort(key=lambda x: x["date"])

    # M2 / M1
    m2_m1: list[dict[str, Any]] = []
    for r in m2_rows:
        ym = _fmt_iso_date(r.get("REPORT_DATE", ""))[:7]
        if ym and r.get("BASIC_CURRENCY_SAME") is not None and r.get("CURRENCY_SAME") is not None:
            m2_m1.append({
                "date": ym,
                "m2": round(float(r["BASIC_CURRENCY_SAME"]), 2),
                "m1": round(float(r["CURRENCY_SAME"]), 2),
            })
    m2_m1.sort(key=lambda x: x["date"])

    # 10Y / 2Y China Treasury yield (daily) + latest LPR
    bond_yield: list[dict[str, Any]] = []
    for r in bond_rows:
        dt = _fmt_iso_date(r.get("SOLAR_DATE", ""))
        y10 = r.get("EMM00166466")
        y2 = r.get("EMM00588704")
        if dt and y10 is not None:
            bond_yield.append({
                "date": dt,
                "y10": round(float(y10), 4),
                "y2": round(float(y2), 4) if y2 is not None else None,
            })
    bond_yield.sort(key=lambda x: x["date"])

    latest_lpr = None
    if lpr_rows:
        r0 = lpr_rows[0]
        latest_lpr = {
            "date": _fmt_iso_date(r0.get("TRADE_DATE", "")),
            "lpr1y": round(float(r0["LPR1Y"]), 2) if r0.get("LPR1Y") is not None else None,
            "lpr5y": round(float(r0["LPR5Y"]), 2) if r0.get("LPR5Y") is not None else None,
        }

    return {
        "cpiPpi": cpi_ppi,
        "pmi": pmi,
        "m2M1": m2_m1,
        "bondYield": bond_yield,
        "latestLpr": latest_lpr,
    }


def _read_cache(cache_path: Path) -> dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write_cache(cache_path: Path, data: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(cache_path)


class LiveMarketService:
    """Thread-safe cached gateway to official/authoritative market & macro feeds."""

    def __init__(self, cache_path: Path, allow_network: bool = True) -> None:
        self.cache_path = cache_path
        self.allow_network = allow_network
        self._mem: dict[str, Any] = _read_cache(cache_path)

    def _is_fresh(self, ts: float | None) -> bool:
        return bool(ts and (time.time() - float(ts)) < CACHE_TTL_SECONDS)

    def _save(self) -> None:
        try:
            _write_cache(self.cache_path, self._mem)
        except OSError:
            pass

    def ensure_core_loaded(self, force_refresh: bool = False) -> dict[str, Any]:
        """Load or refresh core macro/index/margin/industry datasets in parallel."""
        if not force_refresh and self._is_fresh(self._mem.get("coreFetchedAt")) and self._mem.get("csindex"):
            return self._mem
        if not self.allow_network:
            return self._mem

        csindex_out: dict[str, list[dict[str, Any]]] = dict(self._mem.get("csindex") or {})
        tencent_idx_out: dict[str, list[dict[str, Any]]] = dict(self._mem.get("tencentIndices") or {})
        margin_out: list[dict[str, Any]] = list(self._mem.get("margin") or [])
        macro_out: dict[str, Any] = dict(self._mem.get("macro") or {})

        with ThreadPoolExecutor(max_workers=10) as pool:
            csi_futs = {code: pool.submit(fetch_csindex_recent, code) for code in CSINDEX_EXTRA_CODES}
            tx_futs = {key: pool.submit(fetch_tencent_daily, sym, 320) for key, sym in TENCENT_INDEX_SYMBOLS.items()}
            margin_fut = pool.submit(fetch_margin_history, 260)
            macro_fut = pool.submit(fetch_macro_indicators)

            for code, fut in csi_futs.items():
                try:
                    rows = fut.result()
                    if rows:
                        csindex_out[code] = rows
                except Exception:
                    pass

            for key, fut in tx_futs.items():
                try:
                    rows = fut.result()
                    if rows:
                        tencent_idx_out[key] = rows
                except Exception:
                    pass

            try:
                m_rows = margin_fut.result()
                if m_rows:
                    margin_out = m_rows
            except Exception:
                pass

            try:
                mac = macro_fut.result()
                if mac:
                    macro_out = mac
            except Exception:
                pass

        self._mem["csindex"] = csindex_out
        self._mem["tencentIndices"] = tencent_idx_out
        self._mem["margin"] = margin_out
        self._mem["macro"] = macro_out
        self._mem["coreFetchedAt"] = time.time()
        self._save()
        return self._mem

    def get_csindex_series(self, code: str) -> list[dict[str, Any]]:
        self.ensure_core_loaded()
        return list((self._mem.get("csindex") or {}).get(code) or [])

    def get_tencent_index_series(self, item_id: str) -> list[dict[str, Any]]:
        self.ensure_core_loaded()
        return list((self._mem.get("tencentIndices") or {}).get(item_id) or [])

    def get_margin_series(self) -> list[dict[str, Any]]:
        self.ensure_core_loaded()
        return list(self._mem.get("margin") or [])

    def get_macro_data(self) -> dict[str, Any]:
        self.ensure_core_loaded()
        return dict(self._mem.get("macro") or {})

    def get_stock_series(
        self,
        code: str,
        freq: str = "day",
        force_refresh: bool = False,
    ) -> list[dict[str, Any]]:
        norm_freq = freq if freq in ("day", "week", "month") else "day"
        if norm_freq == "day":
            bucket = self._mem.setdefault("stocks", {})
            cache_key = code
        else:
            bucket = self._mem.setdefault("stocksKline", {})
            cache_key = f"{code}:{norm_freq}"

        entry = bucket.get(cache_key)
        if not force_refresh and entry and self._is_fresh(entry.get("fetchedAt")) and entry.get("series"):
            return list(entry["series"])
        if not self.allow_network:
            return list(entry["series"]) if entry and entry.get("series") else []
        sym = to_tencent_symbol(code)
        if not sym:
            return []
        try:
            rows = fetch_tencent_kline(sym, freq=norm_freq, count=640)
            if rows:
                bucket[cache_key] = {"fetchedAt": time.time(), "symbol": sym, "freq": norm_freq, "series": rows}
                self._save()
                return rows
        except Exception:
            pass
        return list(entry["series"]) if entry and entry.get("series") else []

    def get_fund_series(self, code: str, force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
        """Return (series, source_label). Uses 天天基金 official NAV first, ETF Tencent daily as fallback."""
        funds_cache = self._mem.setdefault("funds", {})
        entry = funds_cache.get(code)
        if not force_refresh and entry and self._is_fresh(entry.get("fetchedAt")) and entry.get("series"):
            return list(entry["series"]), str(entry.get("source") or "天天基金网官方净值")
        if not self.allow_network:
            if entry and entry.get("series"):
                return list(entry["series"]), str(entry.get("source") or "天天基金网官方净值")
            return [], ""

        try:
            rows = fetch_tiantian_fund_nav(code, max_points=360)
            if rows:
                src = "天天基金网官方单位净值（fund.eastmoney.com）"
                funds_cache[code] = {"fetchedAt": time.time(), "source": src, "series": rows}
                self._save()
                return rows, src
        except Exception:
            pass

        # Fallback for exchange-traded ETFs if pingzhongdata is unavailable
        sym = to_tencent_symbol(code)
        if sym:
            try:
                etf_rows = fetch_tencent_daily(sym, count=320)
                if etf_rows:
                    nav_rows = [
                        {"date": r["date"], "nav": r["close"], "changePct": r["changePct"]}
                        for r in etf_rows
                    ]
                    src = "腾讯财经场内ETF前复权行情（web.ifzq.gtimg.cn）"
                    funds_cache[code] = {"fetchedAt": time.time(), "source": src, "series": nav_rows}
                    self._save()
                    return nav_rows, src
            except Exception:
                pass

        if entry and entry.get("series"):
            return list(entry["series"]), str(entry.get("source") or "天天基金网官方净值")
        return [], ""

    def refresh_portfolio_quotes(self, stock_codes: list[str], fund_codes: list[str], force_refresh: bool = False) -> None:
        """Warm/refresh quotes for all user-held stocks & funds concurrently."""
        if not self.allow_network:
            return
        if force_refresh:
            kline_bucket = self._mem.setdefault("stocksKline", {})
            for c in stock_codes:
                for fq in ("week", "month"):
                    key = f"{c}:{fq}"
                    if key in kline_bucket:
                        kline_bucket[key]["fetchedAt"] = 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(self.get_stock_series, c, "day", force_refresh) for c in stock_codes]
            futs += [pool.submit(self.get_fund_series, c, force_refresh) for c in fund_codes]
            for f in futs:
                try:
                    f.result()
                except Exception:
                    pass

    def refresh_all(self, stock_codes: list[str], fund_codes: list[str]) -> dict[str, Any]:
        """Force-refresh all core + portfolio official data sources."""
        self.ensure_core_loaded(force_refresh=True)
        self.refresh_portfolio_quotes(stock_codes, fund_codes, force_refresh=True)
        latest_dates = []
        for s in (self._mem.get("csindex") or {}).values():
            if s:
                latest_dates.append(s[-1]["date"])
        if self._mem.get("margin"):
            latest_dates.append(self._mem["margin"][-1]["date"])
        return {
            "csindexCount": len(self._mem.get("csindex") or {}),
            "tencentIndicesCount": len(self._mem.get("tencentIndices") or {}),
            "marginDays": len(self._mem.get("margin") or []),
            "latestDate": max(latest_dates) if latest_dates else "",
        }
