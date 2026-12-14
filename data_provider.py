"""Financial data provider adapter & structured sample datasets for Finance Fabric.

Architecture note:
All frontend views read through `FinanceDataProvider.get_catalog()` and
`FinanceDataProvider.get_detail(domain, category, item_id, range_key)`.
To connect real market/macro APIs later (e.g. AkShare, Tushare, Eastmoney),
subclass or register a provider hook on `FinanceDataProvider` without modifying UI code.
"""

from __future__ import annotations

import hashlib
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from books_service import BOOK_CATEGORY_LABELS, VipBooksService
from csindex_service import (
    build_csi_index_detail,
    get_csi_index_summary,
    load_csindex_bundle,
)
from functional_medicine_service import GROUP_DEFINITIONS, FunctionalMedicineService
from index_valuation_service import get_index_valuation_data
from market_bottom_service import build_market_bottom_detail
from live_market_service import LiveMarketService
from macro_strategy_service import build_macro_strategy_detail, load_macro_strategy_dataset
from my_ebooks_service import MyEbooksService
from portfolio_store import PortfolioStore
from six_dimensions_service import (
    build_six_dimensions_detail,
    get_six_dimensions_summary,
)

RANGE_POINTS = {
    "1M": 22,
    "3M": 66,
    "6M": 130,
    "1Y": 240,
    "3Y": 240,
    "5Y": 240,
    "ALL": 240,
}

RANGE_DAYS = {
    "1M": 31,
    "3M": 93,
    "6M": 184,
    "1Y": 366,
    "3Y": 366 * 3,
    "5Y": 366 * 5,
    "ALL": None,
}

FREQ_LABELS = {
    "day": "日线",
    "week": "周线",
    "month": "月线",
}


def _stock_currency(code: str) -> tuple[str, str]:
    c = (code or "").strip().upper()
    if c.endswith(".HK"):
        return "HK$", "港元"
    if c.endswith(".US"):
        return "$", "美元"
    return "¥", "元"


def _stock_price_decimals(code: str, price: float) -> int:
    c = (code or "").strip().upper()
    base = c.split(".")[0]
    if base.startswith(("51", "58", "56", "15")) and len(base) == 6:
        return 3
    return 3 if 0 < abs(price) < 5 else 2


def _slice_series_by_range(series: list[dict[str, Any]], range_key: str) -> list[dict[str, Any]]:
    if not series or range_key == "ALL":
        return list(series)
    days = RANGE_DAYS.get(range_key)
    if not days:
        return list(series)
    try:
        latest_dt = date.fromisoformat(series[-1]["date"])
        cutoff = (latest_dt - timedelta(days=days)).isoformat()
        sliced = [r for r in series if r["date"] >= cutoff]
        if len(sliced) >= 2:
            return sliced
    except Exception:
        pass
    return list(series[-2:]) if len(series) >= 2 else list(series)


def _resolve_trade_markers(
    trades: list[dict[str, Any]] | None,
    dates: list[str],
    freq: str,
    latest_price: float,
    ccy_sym: str,
) -> list[dict[str, Any]]:
    """Map stored buy/sell trades to x-axis dates of the currently displayed day/week/month chart."""
    if not trades or not dates:
        return []
    first_d, last_d = dates[0], dates[-1]
    date_set = set(dates)
    week_map: dict[tuple[int, int], str] = {}
    month_map: dict[str, str] = {}
    if freq == "week":
        for d in dates:
            try:
                iso = date.fromisoformat(d).isocalendar()
                week_map[(iso.year, iso.week)] = d
            except ValueError:
                continue
    elif freq == "month":
        for d in dates:
            month_map[d[:7]] = d

    markers: list[dict[str, Any]] = []
    for t in trades:
        raw_date = str(t.get("date") or "").strip().replace("/", "-")
        if not raw_date:
            continue
        try:
            t_dt = date.fromisoformat(raw_date)
            t_iso = t_dt.isoformat()
            price = float(t.get("price", 0))
            shares = float(t.get("shares", 0))
        except (TypeError, ValueError):
            continue
        if price <= 0:
            continue

        matched_x: str | None = None
        if freq == "month":
            matched_x = month_map.get(t_iso[:7])
        elif freq == "week":
            iso = t_dt.isocalendar()
            matched_x = week_map.get((iso.year, iso.week))
        else:
            if t_iso in date_set:
                matched_x = t_iso
            elif first_d <= t_iso <= last_d:
                matched_x = next((d for d in dates if d >= t_iso), None)

        if not matched_x:
            continue

        pnl_pct = round(((latest_price - price) / price) * 100.0, 2) if price else 0.0
        side = str(t.get("side") or "buy").lower()
        side_label = "买" if side == "buy" else "卖"
        markers.append({
            "xDate": matched_x,
            "tradeDate": t_iso,
            "price": round(price, 4),
            "shares": shares,
            "side": side,
            "broker": str(t.get("broker") or ""),
            "pnlPct": pnl_pct,
            "ccySym": ccy_sym,
            "shortLabel": f"{t_iso[5:]} {side_label}{price:g}",
        })
    return markers


MACRO_RANGE_MONTHS = {
    "1M": 6,
    "3M": 12,
    "6M": 18,
    "1Y": 24,
    "ALL": 36,
}


def _seed_float(key: str, index: int) -> float:
    digest = hashlib.sha256(f"{key}:{index}".encode("utf-8")).digest()
    return (int.from_bytes(digest[:4], "big") / 0xFFFFFFFF) * 2.0 - 1.0


def _trading_dates(count: int, end: date | None = None) -> list[str]:
    cursor = end or date.today()
    dates: list[str] = []
    while len(dates) < count:
        if cursor.weekday() < 5:
            dates.append(cursor.isoformat())
        cursor -= timedelta(days=1)
    dates.reverse()
    return dates


def _monthly_dates(count: int, end: date | None = None) -> list[str]:
    cursor = end or date.today()
    y, m = cursor.year, cursor.month
    out: list[str] = []
    for _ in range(count):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    out.reverse()
    return out


def _generate_price_series(
    seed_key: str,
    target_last: float,
    count: int,
    volatility: float = 0.014,
    drift: float = 0.0004,
) -> tuple[list[float], list[float]]:
    """Generate a deterministic daily close series ending at `target_last` plus volume."""
    raw = [1.0]
    for i in range(1, count):
        shock = _seed_float(seed_key, i) * volatility
        wave = math.sin(i / 14.0) * (volatility * 0.35)
        raw.append(max(0.2, raw[-1] * (1.0 + drift + shock + wave)))
    scale = target_last / raw[-1]
    closes = [round(v * scale, 4 if target_last < 10 else 2) for v in raw]
    closes[-1] = round(target_last, 4 if target_last < 10 else 2)
    volumes = [
        round(100 + abs(_seed_float(f"{seed_key}:vol", i)) * 180 + (15 if i > 0 and closes[i] > closes[i - 1] else 0), 1)
        for i in range(count)
    ]
    return closes, volumes


def _format_signed_pct(val: float) -> str:
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.2f}%"


def _format_currency(val: float) -> str:
    if abs(val) >= 10000:
        return f"¥{val / 10000:.2f}万"
    return f"¥{val:,.2f}"


MACRO_INDICES = [
    {"id": "sh-index", "code": "000001.SH", "csiCode": "000001", "name": "上证指数", "last": 3368.42, "changePct": 0.74, "pe": 14.2, "pb": 1.32, "pePercentile": "46%", "turnover": "5,420亿", "vol": 0.011, "drift": 0.0003},
    {"id": "csi300", "code": "000300.SH", "csiCode": "000300", "name": "沪深300", "last": 3942.18, "changePct": 0.92, "pe": 12.6, "pb": 1.35, "pePercentile": "41%", "turnover": "3,180亿", "vol": 0.012, "drift": 0.0004},
    {"id": "chinext", "code": "399006.SZ", "csiCode": None, "name": "创业板指", "last": 2186.55, "changePct": 1.56, "pe": 31.4, "pb": 3.82, "pePercentile": "34%", "turnover": "2,890亿", "vol": 0.018, "drift": 0.0006},
    {"id": "star50", "code": "000688.SH", "csiCode": "000688", "name": "科创50", "last": 1024.80, "changePct": -0.48, "pe": 48.2, "pb": 3.95, "pePercentile": "52%", "turnover": "1,120亿", "vol": 0.021, "drift": 0.0005},
    {"id": "hsi", "code": "HSI.HK", "csiCode": None, "name": "恒生指数", "last": 20485.60, "changePct": 1.12, "pe": 9.8, "pb": 1.04, "pePercentile": "28%", "turnover": "1,480亿港元", "vol": 0.016, "drift": 0.0005},
    {"id": "ixic", "code": "IXIC.US", "csiCode": None, "name": "纳斯达克综合", "last": 19120.40, "changePct": 0.65, "pe": 33.8, "pb": 6.10, "pePercentile": "76%", "turnover": "680亿美元", "vol": 0.014, "drift": 0.0007},
]

MACRO_MARGIN = [
    {"id": "margin-total", "code": "MARGIN.ALL", "name": "全市场两融余额", "last": 18462.5, "unit": "亿元", "changePct": 0.85, "netFlow": "+96.4亿", "ratio": "2.48%", "desc": "沪深北三市融资余额与融券余额合计，反映市场杠杆风险偏好。"},
    {"id": "margin-buy", "code": "FINANCE.BUY", "name": "融资余额与净买入", "last": 18351.2, "unit": "亿元", "changePct": 0.88, "netFlow": "+98.1亿", "ratio": "9.12% 占成交", "desc": "融资余额与单日融资净买入额（融资买入额 - 融资偿还额），反映杠杆资金净流向。"},
    {"id": "margin-short", "code": "SHORT.BAL", "name": "融券余额趋势", "last": 111.3, "unit": "亿元", "changePct": -1.42, "netFlow": "-1.7亿", "ratio": "0.60% 占两融", "desc": "全市场融券余额变化趋势，反映融券做空规模与市场对冲需求。"},
    {"id": "margin-ratio", "code": "MARGIN.CAP", "name": "两融占流通市值比", "last": 2.48, "unit": "%", "changePct": 0.04, "netFlow": "+0.04pct", "ratio": "健康杠杆区间", "desc": "两融余额占A股流通总市值比例，通常 2.0%-2.8% 为健康活跃区间。"},
]

MACRO_INDICATORS = [
    {"id": "cpi-ppi", "code": "CN.PRICE", "name": "CPI / PPI 同比", "last": "0.6% / -1.8%", "changePct": 0.20, "primary": 0.6, "secondary": -1.8, "primaryName": "CPI 同比 (%)", "secondaryName": "PPI 同比 (%)", "desc": "国家统计局发布的居民消费价格指数（CPI）与工业生产者出厂价格指数（PPI）同比增速。"},
    {"id": "pmi", "code": "CN.PMI", "name": "制造业 / 非制造业 PMI", "last": "50.4 / 50.8", "changePct": 0.30, "primary": 50.4, "secondary": 50.8, "primaryName": "制造业 PMI", "secondaryName": "非制造业 PMI", "desc": "国家统计局发布的官方制造业与非制造业采购经理指数，50 为荣枯分界线。"},
    {"id": "tsf-m2", "code": "CN.M2M1", "name": "M2 / M1 货币供应同比", "last": "7.5% / 4.4%", "changePct": 0.15, "primary": 7.5, "secondary": 4.4, "primaryName": "M2 同比 (%)", "secondaryName": "M1 同比 (%)", "desc": "中国人民银行发布的广义货币（M2）与狭义货币（M1）同比增速，观察流动性与剪刀差变化。"},
    {"id": "yield-10y", "code": "CN.10Y", "name": "中债 10Y / 2Y 国债收益率", "last": "1.56% / 1.18%", "changePct": -0.03, "primary": 1.56, "secondary": 1.18, "primaryName": "10Y 国债收益率 (%)", "secondaryName": "2Y 国债收益率 (%)", "desc": "中债估值中心发布的中国国债到期收益率曲线，衡量无风险利率与期限利差。"},
]

MICRO_INDUSTRIES = [
    {"id": "ind-semi", "code": "H30184.CSI", "csiCode": "H30184", "name": "半导体与算力", "last": 4620.5, "changePct": 2.14, "prosperity": 84, "pe": 52.3, "revGrowth": "+21.4%", "profitGrowth": "+34.2%", "summary": "跟踪中证全指半导体指数（H30184），覆盖AI算力芯片、先进封装、晶圆代工与国产设备材料龙头。"},
    {"id": "ind-newenergy", "code": "399808.CSI", "csiCode": "399808", "name": "新能源与储能", "last": 3145.2, "changePct": 1.38, "prosperity": 72, "pe": 21.6, "revGrowth": "+11.8%", "profitGrowth": "+14.5%", "summary": "跟踪中证新能源指数（399808），涵盖锂电、储能、光伏、风电与特高压核心产业链。"},
    {"id": "ind-ai", "code": "930713.CSI", "csiCode": "930713", "name": "人工智能应用", "last": 2890.8, "changePct": 1.85, "prosperity": 81, "pe": 46.8, "revGrowth": "+18.6%", "profitGrowth": "+22.1%", "summary": "跟踪中证人工智能主题指数（930713），覆盖算力基础设施、大模型算法与行业级AI应用。"},
    {"id": "ind-pharma", "code": "000991.CSI", "csiCode": "000991", "name": "医药生物", "last": 7824.1, "changePct": -0.45, "prosperity": 66, "pe": 27.4, "revGrowth": "+7.2%", "profitGrowth": "+9.8%", "summary": "跟踪中证全指医药卫生指数（000991），涵盖创新药、医疗器械、CXO与消费医疗板块。"},
    {"id": "ind-consumer-elec", "code": "931494.CSI", "csiCode": "931494", "name": "消费电子", "last": 3512.0, "changePct": 0.96, "prosperity": 75, "pe": 29.1, "revGrowth": "+14.9%", "profitGrowth": "+19.3%", "summary": "跟踪中证消费电子主题指数（931494），覆盖端侧AI硬件、光学模组、精密结构件与散热环节。"},
    {"id": "ind-bank", "code": "399986.CSI", "csiCode": "399986", "name": "高股息银行", "last": 4128.6, "changePct": 0.42, "prosperity": 70, "pe": 5.8, "revGrowth": "+1.8%", "profitGrowth": "+3.2%", "summary": "跟踪中证银行指数（399986），具备高股息率与低波动防守特征。"},
]

MICRO_ROTATION = [
    {
        "id": "rot-5d",
        "code": "ROT.5D",
        "name": "近 5 日行业涨跌幅排行",
        "last": "+4.82% 领涨",
        "changePct": 4.82,
        "periodLabel": "近 5 个交易日",
        "sectors": [
            ("半导体", 4.82, 42.5, 52.3),
            ("计算机", 3.94, 31.2, 48.1),
            ("通信", 3.25, 24.8, 30.4),
            ("电力设备", 2.61, 18.6, 21.6),
            ("非银金融", 2.15, 29.4, 16.2),
            ("汽车", 1.48, 11.2, 24.5),
            ("银行", 0.72, 6.8, 5.8),
            ("医药生物", -0.54, -8.4, 27.4),
            ("食品饮料", -0.88, -12.1, 21.8),
            ("煤炭", -1.35, -9.6, 10.4),
        ],
    },
    {
        "id": "rot-20d",
        "code": "ROT.20D",
        "name": "近 20 日行业强弱与资金流",
        "last": "+9.45% 领涨",
        "changePct": 9.45,
        "periodLabel": "近 20 个交易日",
        "sectors": [
            ("半导体", 9.45, 118.4, 52.3),
            ("通信", 8.12, 76.2, 30.4),
            ("电力设备", 6.38, 54.0, 21.6),
            ("消费电子", 5.84, 48.5, 29.1),
            ("非银金融", 5.10, 62.8, 16.2),
            ("机械设备", 3.42, 22.1, 26.8),
            ("银行", 2.65, 31.4, 5.8),
            ("公用事业", 1.18, 9.2, 17.5),
            ("医药生物", -1.24, -18.5, 27.4),
            ("房地产", -2.90, -26.3, 14.2),
        ],
    },
    {
        "id": "rot-60d",
        "code": "ROT.60D",
        "name": "近 60 日风格与估值轮动",
        "last": "+16.20% 领涨",
        "changePct": 16.20,
        "periodLabel": "近 60 个交易日",
        "sectors": [
            ("人工智能", 16.20, 195.0, 46.8),
            ("半导体", 14.85, 182.6, 52.3),
            ("通信", 12.40, 110.5, 30.4),
            ("非银金融", 10.15, 128.4, 16.2),
            ("电力设备", 8.90, 84.2, 21.6),
            ("银行", 6.45, 72.0, 5.8),
            ("家用电器", 5.20, 36.8, 14.8),
            ("食品饮料", 2.10, 14.5, 21.8),
            ("医药生物", 0.85, -4.2, 27.4),
            ("煤炭", -2.40, -21.8, 10.4),
        ],
    },
]

MICRO_REPORTS = [
    {
        "id": "rep-semi-2026",
        "code": "RPT.SEMI",
        "name": "半导体国产替代与 AI 算力深度跟踪",
        "last": "景气度 84",
        "changePct": 2.14,
        "tag": "科技硬件",
        "rating": "超配",
        "summary": "全球云厂商 AI 资本开支维持高景气，国内先进制程扩产叠加设备/材料国产化率抬升，形成双轮驱动。",
        "highlights": [
            "晶圆代工产能利用率连续三个季度环比改善，成熟制程价格企稳。",
            "HBM 与先进封装（CoWoS 类）需求外溢，带动测试与封装设备订单高增。",
            "核心风险：海外出口管制升级、下游消费电子补库不及预期。",
        ],
        "linkedIndustry": "ind-semi",
    },
    {
        "id": "rep-storage-2026",
        "code": "RPT.ESS",
        "name": "储能出海与电网投资周期研判",
        "last": "景气度 72",
        "changePct": 1.38,
        "tag": "电力新能源",
        "rating": "标配偏多",
        "summary": "中东、欧洲及新兴市场大储项目密集落地，叠加国内特高压与配网改造提速，龙头盈利韧性凸显。",
        "highlights": [
            "碳酸锂价格低位企稳，储能系统装机经济性显著增强。",
            "具备海外渠道与本地化服务能力的头部电池与逆变器厂商毛利率保持领先。",
            "核心风险：欧美贸易关税政策扰动、行业价格战反复。",
        ],
        "linkedIndustry": "ind-newenergy",
    },
    {
        "id": "rep-dividend-2026",
        "code": "RPT.DIV",
        "name": "低利率环境下的红利资产配置框架",
        "last": "股息率 4.9%",
        "changePct": 0.42,
        "tag": "策略配置",
        "rating": "底仓配置",
        "summary": "10 年期国债收益率处于 2.1% 附近，自由现金流稳定且分红比例提升的央国企与公用事业板块仍具长期配置吸引力。",
        "highlights": [
            "险资等中长期资金持续增配高股息标的以匹配负债端成本。",
            "优选 ROE 稳定、资本开支下行、分红率具备提升空间的细分方向。",
            "核心风险：经济强复苏引发风格快速向高弹性成长切换。",
        ],
        "linkedIndustry": "ind-bank",
    },
]


class FinanceDataProvider:
    """Authoritative live data provider with local caching and offline fallback."""

    def __init__(self, portfolio_store: PortfolioStore, allow_network: bool = True) -> None:
        self.portfolio_store = portfolio_store
        self.allow_network = allow_network
        self.csi_cache_path = portfolio_store.file_path.parent / "csindex_official_cache.json"
        self.live_market = LiveMarketService(
            portfolio_store.file_path.parent / "live_market_cache.json",
            allow_network=allow_network,
        )
        self.books = VipBooksService(
            portfolio_store.file_path.parent,
            allow_network=allow_network,
        )
        papers_dir = (
            portfolio_store.file_path.parent.parent / "papers"
            if portfolio_store.file_path.parent.name == "data"
            else portfolio_store.file_path.parent / "papers"
        )
        self.func_med = FunctionalMedicineService(
            papers_dir,
            allow_network=allow_network,
        )
        self.my_ebooks = MyEbooksService(
            Path(__file__).resolve().parent / "data" / "cache" / "my_ebooks",
        )
        self._custom_handlers: dict[tuple[str, str], Any] = {}

    def register_handler(self, domain: str, category: str, handler: Any) -> None:
        """Extension hook for plugging in additional live data sources."""
        self._custom_handlers[(domain, category)] = handler

    def _enrich_portfolio(self, portfolio: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
        """Overlay live official prices/NAVs onto user's local portfolio holdings."""
        stock_codes = [s["code"] for s in portfolio["stocks"]]
        fund_codes = [f["code"] for f in portfolio["funds"]]
        self.live_market.refresh_portfolio_quotes(stock_codes, fund_codes, force_refresh=False)

        stocks_out = []
        for s in portfolio["stocks"]:
            item = dict(s)
            series = self.live_market.get_stock_series(s["code"])
            if series:
                item["currentPrice"] = series[-1]["close"]
                item["dailyChangePct"] = series[-1]["changePct"]
                item["latestDate"] = series[-1]["date"]
                item["liveSource"] = "腾讯财经前复权行情（web.ifzq.gtimg.cn）"
            stocks_out.append(item)

        funds_out = []
        for f in portfolio["funds"]:
            item = dict(f)
            series, src = self.live_market.get_fund_series(f["code"])
            if series:
                item["currentNav"] = series[-1]["nav"]
                item["dailyChangePct"] = series[-1]["changePct"]
                item["latestDate"] = series[-1]["date"]
                item["liveSource"] = src
            funds_out.append(item)

        return {"stocks": stocks_out, "funds": funds_out}

    def refresh_all(self) -> dict[str, Any]:
        """Force-refresh ALL official/authoritative live data sources in parallel."""
        portfolio = self.portfolio_store.load()
        stock_codes = [s["code"] for s in portfolio["stocks"]]
        fund_codes = [f["code"] for f in portfolio["funds"]]

        with ThreadPoolExecutor(max_workers=5) as pool:
            f_csi = pool.submit(
                load_csindex_bundle,
                self.csi_cache_path,
                self.allow_network,
                True,
            )
            f_live = pool.submit(self.live_market.refresh_all, stock_codes, fund_codes)
            f_books = pool.submit(self.books.get_all_books, True)
            f_papers = pool.submit(self.func_med.ensure_catalog_loaded, True)
            f_macro_strat = pool.submit(load_macro_strategy_dataset, True) if self.allow_network else None
            f_bottom = pool.submit(
                build_market_bottom_detail,
                self.csi_cache_path,
                self.live_market,
                self.allow_network,
                True,
            ) if self.allow_network else None
            bundle = f_csi.result()
            live_stats = f_live.result()
            f_books.result()
            f_papers.result()
            if f_macro_strat is not None:
                f_macro_strat.result()
            if f_bottom is not None:
                try:
                    f_bottom.result()
                except Exception:
                    pass

        s_985 = bundle["series"]["000985"]
        s_h985 = bundle["series"]["H00985"]
        dates = [s_985[-1]["date"], s_h985[-1]["date"]]
        if live_stats.get("latestDate"):
            dates.append(live_stats["latestDate"])
        latest_date = max(dates)
        return {
            "ok": True,
            "asOfDate": date.today().isoformat(),
            "refreshedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "latestTradingDate": latest_date,
            "csiDays": len(s_985),
            "liveStats": live_stats,
            "source": "中证指数官网 / 东方财富官方宏观两融库 / 腾讯财经 / 天天基金网",
        }

    def _live_index_summary(self, item: dict[str, Any]) -> dict[str, Any]:
        out = dict(item)
        series = (
            self.live_market.get_csindex_series(item["csiCode"])
            if item.get("csiCode")
            else self.live_market.get_tencent_index_series(item["id"])
        )
        if series:
            last = series[-1]
            out["last"] = last["close"]
            out["changePct"] = last["changePct"]
            out["latestDate"] = last["date"]
            if last.get("pe") is not None:
                out["pe"] = last["pe"]
            if last.get("val"):
                out["turnover"] = f"{last['val']:,.1f}亿"
        return out

    def _live_margin_summaries(self) -> list[dict[str, Any]]:
        series = self.live_market.get_margin_series()
        if len(series) < 2:
            return [dict(x) for x in MACRO_MARGIN]
        last = series[-1]
        prev = series[-2]
        rzrq_delta = round(last["rzrq"] - prev["rzrq"], 2)
        rzrq_pct = round((rzrq_delta / prev["rzrq"]) * 100.0, 2) if prev["rzrq"] else 0.0
        rzye_delta = round(last["rzye"] - prev["rzye"], 2)
        rzye_pct = round((rzye_delta / prev["rzye"]) * 100.0, 2) if prev["rzye"] else 0.0
        rqye_delta = round(last["rqye"] - prev["rqye"], 2)
        rqye_pct = round((rqye_delta / prev["rqye"]) * 100.0, 2) if prev["rqye"] else 0.0
        ratio_delta = round(last["ratio"] - prev["ratio"], 2)
        rq_share = round((last["rqye"] / last["rzrq"]) * 100.0, 2) if last["rzrq"] else 0.0

        overrides = {
            "margin-total": {
                "last": last["rzrq"],
                "changePct": rzrq_pct,
                "netFlow": f"{'+' if rzrq_delta >= 0 else ''}{rzrq_delta:.1f}亿",
                "ratio": f"占流通市值 {last['ratio']:.2f}%",
            },
            "margin-buy": {
                "last": last["rzye"],
                "changePct": rzye_pct,
                "netFlow": f"净买 {'+' if last['rzjme'] >= 0 else ''}{last['rzjme']:.1f}亿",
                "ratio": f"融资余额占比 {100.0 - rq_share:.2f}%",
            },
            "margin-short": {
                "last": last["rqye"],
                "changePct": rqye_pct,
                "netFlow": f"{'+' if rqye_delta >= 0 else ''}{rqye_delta:.1f}亿",
                "ratio": f"占两融 {rq_share:.2f}%",
            },
            "margin-ratio": {
                "last": last["ratio"],
                "changePct": ratio_delta,
                "netFlow": f"{'+' if ratio_delta >= 0 else ''}{ratio_delta:.2f}pct",
                "ratio": f"截至 {last['date']}",
            },
        }
        return [{**x, **overrides.get(x["id"], {})} for x in MACRO_MARGIN]

    def _live_macro_indicator_summaries(self) -> list[dict[str, Any]]:
        macro = self.live_market.get_macro_data()
        out = []
        for x in MACRO_INDICATORS:
            item = dict(x)
            if x["id"] == "cpi-ppi" and macro.get("cpiPpi"):
                last = macro["cpiPpi"][-1]
                prev = macro["cpiPpi"][-2] if len(macro["cpiPpi"]) >= 2 else last
                item["last"] = f"{last['cpi']:.1f}% / {last['ppi']:.1f}%"
                item["changePct"] = round(last["cpi"] - prev["cpi"], 2)
                item["meta"] = f"国家统计局 · {last['date']}"
            elif x["id"] == "pmi" and macro.get("pmi"):
                last = macro["pmi"][-1]
                prev = macro["pmi"][-2] if len(macro["pmi"]) >= 2 else last
                item["last"] = f"{last['mfg']:.1f} / {last['nonMfg']:.1f}"
                item["changePct"] = round(last["mfg"] - prev["mfg"], 2)
                item["meta"] = f"国家统计局 · {last['date']}"
            elif x["id"] == "tsf-m2" and macro.get("m2M1"):
                last = macro["m2M1"][-1]
                prev = macro["m2M1"][-2] if len(macro["m2M1"]) >= 2 else last
                item["last"] = f"{last['m2']:.1f}% / {last['m1']:.1f}%"
                item["changePct"] = round(last["m2"] - prev["m2"], 2)
                item["meta"] = f"央行官网 · {last['date']}"
            elif x["id"] == "yield-10y" and macro.get("bondYield"):
                last = macro["bondYield"][-1]
                prev = macro["bondYield"][-2] if len(macro["bondYield"]) >= 2 else last
                item["last"] = f"{last['y10']:.2f}%"
                item["changePct"] = round((last["y10"] - prev["y10"]) * 100.0, 2)
                item["meta"] = f"中债估值 · {last['date']}"
            else:
                item["meta"] = "月度更新"
            out.append(item)
        return out

    def _live_industry_summary(self, item: dict[str, Any]) -> dict[str, Any]:
        out = dict(item)
        series = self.live_market.get_csindex_series(item["csiCode"])
        if series:
            last = series[-1]
            out["last"] = last["close"]
            out["changePct"] = last["changePct"]
            out["latestDate"] = last["date"]
            if last.get("pe") is not None:
                out["pe"] = last["pe"]
        return out

    def _compute_live_rotation_sectors(self, lookback: int) -> list[tuple[str, float, float, float]]:
        """Compute real N-day industry rotation from official CSIndex industry indices."""
        rows: list[tuple[str, float, float, float]] = []
        for ind in MICRO_INDUSTRIES:
            series = self.live_market.get_csindex_series(ind["csiCode"])
            if len(series) > lookback:
                base = series[-1 - lookback]["close"]
                curr = series[-1]["close"]
                ret = round(((curr - base) / base) * 100.0, 2) if base else 0.0
                avg_val = round(
                    sum(float(x.get("val") or 0.0) for x in series[-lookback:]) / lookback,
                    1,
                )
                pe = series[-1].get("pe") if series[-1].get("pe") is not None else ind["pe"]
                rows.append((ind["name"], ret, avg_val, float(pe)))
        rows.sort(key=lambda x: x[1], reverse=True)
        return rows

    def get_catalog(self) -> dict[str, Any]:
        self.live_market.ensure_core_loaded()
        portfolio = self._enrich_portfolio(self.portfolio_store.load())
        stock_items = []
        for s in portfolio["stocks"]:
            pnl_pct = ((s["currentPrice"] - s["costPrice"]) / s["costPrice"]) * 100.0
            ccy_sym, _ = _stock_currency(s["code"])
            dec = _stock_price_decimals(s["code"], s["currentPrice"])
            stock_items.append({
                "id": s["id"],
                "code": s["code"],
                "name": s["name"],
                "meta": s.get("sector", "股票"),
                "value": f"{ccy_sym}{s['currentPrice']:.{dec}f}",
                "changePct": round(s.get("dailyChangePct", 0.0), 2),
                "subBadge": f"盈亏 {_format_signed_pct(pnl_pct)}",
            })

        fund_items = []
        for f in portfolio["funds"]:
            pnl_pct = ((f["currentNav"] - f["costNav"]) / f["costNav"]) * 100.0
            fund_items.append({
                "id": f["id"],
                "code": f["code"],
                "name": f["name"],
                "meta": f.get("category", "基金"),
                "value": f"{f['currentNav']:.4f}",
                "changePct": round(f.get("dailyChangePct", 0.0), 2),
                "subBadge": f"收益 {_format_signed_pct(pnl_pct)}",
            })

        overview_summary = self._compute_portfolio_totals(portfolio)
        overview_items = [
            {
                "id": "portfolio-summary",
                "code": "PORTFOLIO",
                "name": "我的资产总览",
                "meta": f"{len(portfolio['stocks'])} 股票 · {len(portfolio['funds'])} 基金",
                "value": _format_currency(overview_summary["totalValue"]),
                "changePct": round(overview_summary["totalPnlPct"], 2),
                "subBadge": "累计收益率",
            },
            {
                "id": "portfolio-allocation",
                "code": "ALLOCATION",
                "name": "资产与行业分布",
                "meta": "股基比例与集中度",
                "value": f"股票 {overview_summary['stockWeight']:.0f}%",
                "changePct": round(overview_summary["dailyPnlPct"], 2),
                "subBadge": "当日估算涨跌",
            },
        ]

        six_dim_item = get_six_dimensions_summary(
            self.csi_cache_path,
            self.live_market,
            allow_network=self.allow_network,
        )
        live_indices = [
            get_csi_index_summary(self.csi_cache_path, "000985", allow_network=self.allow_network),
            get_csi_index_summary(self.csi_cache_path, "H00985", allow_network=self.allow_network),
            *[self._live_index_summary(x) for x in MACRO_INDICES],
        ]
        live_margin = self._live_margin_summaries()
        live_indicators = self._live_macro_indicator_summaries()
        live_industries = [self._live_industry_summary(x) for x in MICRO_INDUSTRIES]

        rot_items = []
        rot_windows = {"rot-5d": 5, "rot-20d": 20, "rot-60d": 60}
        for r in MICRO_ROTATION:
            live_secs = self._compute_live_rotation_sectors(rot_windows.get(r["id"], 20))
            if live_secs:
                top_name, top_ret = live_secs[0][0], live_secs[0][1]
                rot_items.append({
                    "id": r["id"],
                    "code": r["code"],
                    "name": r["name"],
                    "meta": f"{r['periodLabel']} · 领涨 {top_name}",
                    "value": f"{_format_signed_pct(top_ret)}",
                    "changePct": top_ret,
                })
            else:
                rot_items.append({
                    "id": r["id"],
                    "code": r["code"],
                    "name": r["name"],
                    "meta": r["periodLabel"],
                    "value": r["last"],
                    "changePct": r["changePct"],
                })

        index_val_item = {
            "id": "index-valuation-percentiles",
            "code": "VAL·15指数",
            "name": "各大指数估值分位点",
            "meta": "A股·红利·港股·美股 · 10Y历史PE/PB/股息率/ERP",
            "value": "15 指数",
            "changePct": 0.0,
            "subBadge": "多维估值",
        }
        market_bottom_item = {
            "id": "market-bottom-check",
            "code": "BOTTOM·五维",
            "name": "判断市场是否跌到位",
            "meta": "政策·两融·宽基ETF·估值·量价综合研判",
            "value": "资金跟踪",
            "changePct": 0.0,
            "subBadge": "底部研判",
        }
        macro_index_items = [six_dim_item]
        for x in live_indices:
            macro_index_items.append({
                "id": x["id"],
                "code": x["code"],
                "name": x["name"],
                "meta": (
                    f"PE {x['pe']} · 截至 {x['latestDate']}"
                    if x.get("latestDate")
                    else f"PE {x['pe']} · 分位 {x['pePercentile']}"
                ),
                "value": f"{x['last']:,.2f}",
                "changePct": x["changePct"],
            })
            if x["id"] == "csi-all-share-tri":
                macro_index_items.append(index_val_item)
                macro_index_items.append(market_bottom_item)

        return {
            "domains": [
                {
                    "id": "macro",
                    "label": "宏观",
                    "categories": [
                        {
                            "id": "indices",
                            "label": "指数走势",
                            "items": macro_index_items,
                        },
                        {
                            "id": "margin",
                            "label": "两融资金",
                            "items": [
                                {
                                    "id": x["id"],
                                    "code": x["code"],
                                    "name": x["name"],
                                    "meta": x["netFlow"],
                                    "value": f"{x['last']:,.2f}{x['unit']}",
                                    "changePct": x["changePct"],
                                }
                                for x in live_margin
                            ],
                        },
                        {
                            "id": "indicators",
                            "label": "宏观指标",
                            "items": [
                                {
                                    "id": "macro-strategy",
                                    "code": "月度复盘",
                                    "name": "宏观策略",
                                    "meta": "工业利润 · 库存 · 估值 · 风格",
                                    "value": "多月回溯",
                                    "changePct": None,
                                },
                                *[
                                    {
                                        "id": x["id"],
                                        "code": x["code"],
                                        "name": x["name"],
                                        "meta": x.get("meta", "月度更新"),
                                        "value": x["last"],
                                        "changePct": x["changePct"],
                                    }
                                    for x in live_indicators
                                ],
                            ],
                        },
                    ],
                },
                {
                    "id": "micro",
                    "label": "微观",
                    "categories": [
                        {
                            "id": "industries",
                            "label": "行业概览",
                            "items": [
                                {
                                    "id": x["id"],
                                    "code": x["code"],
                                    "name": x["name"],
                                    "meta": f"中证官方 · PE {x['pe']}",
                                    "value": f"{x['last']:,.2f}",
                                    "changePct": x["changePct"],
                                }
                                for x in live_industries
                            ],
                        },
                        {
                            "id": "rotation",
                            "label": "板块轮动",
                            "items": rot_items,
                        },
                        {
                            "id": "reports",
                            "label": "行业研报",
                            "items": [
                                {
                                    "id": x["id"],
                                    "code": x["code"],
                                    "name": x["name"],
                                    "meta": f"{x['tag']} · {x['rating']}",
                                    "value": x["last"],
                                    "changePct": x["changePct"],
                                }
                                for x in MICRO_REPORTS
                            ],
                        },
                    ],
                },
                {
                    "id": "books",
                    "label": "读书",
                    "categories": [
                        *[
                            {
                                "id": cat_id,
                                "label": BOOK_CATEGORY_LABELS[cat_id],
                                "items": [
                                    {
                                        "id": f"book-{b['seq_no']}",
                                        "code": f"#{b['seq_no']}",
                                        "name": b["title"],
                                        "meta": str(b.get("authors_text") or "").strip()[:24],
                                        "value": f"豆瓣 {b['douban_rating']}" if b.get("douban_rating") else "精讲好书",
                                        "changePct": None,
                                        "subRight": f"{b['book_publish_year']}年" if b.get("book_publish_year") else "",
                                    }
                                    for b in self.books.get_books_by_category(cat_id)
                                ],
                            }
                            for cat_id in ("invest", "business", "history", "other")
                        ],
                        {
                            "id": "my-ebooks",
                            "label": "我的",
                            "items": self.my_ebooks.get_catalog_items(),
                        },
                    ],
                },
                {
                    "id": "mine",
                    "label": "我的",
                    "categories": [
                        {"id": "stocks", "label": "持有股票", "editable": True, "items": stock_items},
                        {"id": "funds", "label": "持有基金", "editable": True, "items": fund_items},
                        {"id": "overview", "label": "持仓总览", "editable": False, "items": overview_items},
                        {
                            "id": "functional-medicine",
                            "label": "功能医学",
                            "editable": False,
                            "subGroups": [
                                {"id": g["id"], "label": g["label"]} for g in GROUP_DEFINITIONS
                            ],
                            "items": self.func_med.get_sidebar_items(),
                        },
                    ],
                },
            ]
        }

    def get_detail(
        self,
        domain: str,
        category: str,
        item_id: str,
        range_key: str = "3M",
        freq: str = "week",
        year: int | None = None,
        month: int | None = None,
    ) -> dict[str, Any]:
        if range_key not in RANGE_POINTS:
            range_key = "3M"
        if (domain, category) in self._custom_handlers:
            return self._custom_handlers[(domain, category)](item_id, range_key)

        if domain == "macro":
            if category == "indices":
                if item_id == "six-dimensions-market":
                    return build_six_dimensions_detail(
                        self.csi_cache_path,
                        self.live_market,
                        allow_network=self.allow_network,
                    )
                if item_id == "csi-all-share":
                    macro = self.live_market.get_macro_data()
                    bond_rows = macro.get("bondYield") or []
                    bond_10y = float(bond_rows[-1]["y10"]) if bond_rows and bond_rows[-1].get("y10") is not None else 1.56
                    return build_csi_index_detail(
                        self.csi_cache_path,
                        index_code="000985",
                        range_key=range_key,
                        freq=freq,
                        allow_network=self.allow_network,
                        bond_yield_10y=bond_10y,
                    )
                if item_id == "csi-all-share-tri":
                    return build_csi_index_detail(
                        self.csi_cache_path,
                        index_code="H00985",
                        range_key=range_key,
                        freq=freq,
                        allow_network=self.allow_network,
                    )
                if item_id == "market-bottom-check":
                    return build_market_bottom_detail(
                        self.csi_cache_path,
                        self.live_market,
                        allow_network=self.allow_network,
                    )
                if item_id == "index-valuation-percentiles":
                    iv_data = get_index_valuation_data(
                        live_market=self.live_market,
                        allow_network=self.allow_network,
                    )
                    idxs = iv_data.get("indices") or []
                    opp_cnt = sum(1 for x in idxs if (x.get("interpretation") or {}).get("zoneLevel") == "opportunity")
                    low_cnt = sum(1 for x in idxs if (x.get("interpretation") or {}).get("zoneLevel") == "low")
                    high_cnt = sum(1 for x in idxs if (x.get("interpretation") or {}).get("zoneLevel") in ("high", "danger"))
                    return {
                        "id": "index-valuation-percentiles",
                        "domain": "macro",
                        "domainLabel": "宏观",
                        "category": "indices",
                        "categoryLabel": "指数走势",
                        "viewType": "index-valuation",
                        "supportsRange": False,
                        "title": "各大指数估值分位点",
                        "code": "VAL·15大核心指数",
                        "dataSourceNote": "官方/权威多源对齐（中证指数官网 · 国证/深交所 · 蛋卷官方估值 · Yahoo Finance · 美联储FRED）",
                        "subtitle": (
                            f"覆盖 A股宽基、A股红利、成长科创、港股、美股共 15 只核心指数 · "
                            f"支持 3Y/5Y/10Y/上市以来/自定义 · PE/PB/股息率/风险溢价/PS/PCF 全指标切换 · "
                            f"截至 {iv_data.get('updatedDate', '--')}"
                        ),
                        "kpis": [
                            {"label": "覆盖核心指数", "value": f"{len(idxs)} 只", "tone": "neutral"},
                            {"label": "机会/低估区指数", "value": f"{opp_cnt + low_cnt} 只（机会 {opp_cnt}）", "tone": "up"},
                            {"label": "偏高/风险区指数", "value": f"{high_cnt} 只", "tone": "down" if high_cnt >= 6 else "neutral"},
                            {"label": "中美10Y国债锚", "value": f"中 {iv_data.get('cn10y', '--')}% / 美 {iv_data.get('us10y', '--')}%", "tone": "neutral"},
                        ],
                        "indexValuation": iv_data,
                    }
                return self._detail_macro_index(item_id, range_key)
            if category == "margin":
                return self._detail_macro_margin(item_id, range_key)
            if category == "indicators":
                if item_id == "macro-strategy":
                    return build_macro_strategy_detail(year=year, month=month, allow_network=self.allow_network)
                return self._detail_macro_indicator(item_id, range_key)
        elif domain == "micro":
            if category == "industries":
                return self._detail_micro_industry(item_id, range_key)
            if category == "rotation":
                return self._detail_micro_rotation(item_id, range_key)
            if category == "reports":
                return self._detail_micro_report(item_id, range_key)
        elif domain == "books":
            if category == "my-ebooks":
                return self.my_ebooks.get_ebook_detail(item_id)
            return self.books.get_book_detail(category, item_id)
        elif domain == "mine":
            if category == "stocks":
                return self._detail_my_stock(item_id, range_key, freq=freq)
            if category == "funds":
                return self._detail_my_fund(item_id, range_key)
            if category == "overview":
                return self._detail_my_overview(item_id, range_key)
            if category == "functional-medicine":
                return self.func_med.get_paper_detail(item_id)

        raise KeyError(f"未找到指定条目：{domain}/{category}/{item_id}")

    def _detail_macro_index(self, item_id: str, range_key: str) -> dict[str, Any]:
        item = next((x for x in MACRO_INDICES if x["id"] == item_id), None)
        if not item:
            raise KeyError("未找到该指数。")
        n = RANGE_POINTS[range_key]

        raw_series = (
            self.live_market.get_csindex_series(item["csiCode"])
            if item.get("csiCode")
            else self.live_market.get_tencent_index_series(item["id"])
        )
        if raw_series:
            sliced = raw_series[-n:] if range_key != "ALL" else raw_series[-260:]
            dates = [r["date"] for r in sliced]
            closes = [r["close"] for r in sliced]
            has_val = bool(item.get("csiCode")) and any(r.get("val") for r in sliced)
            volumes = [round(r.get("val", 0.0), 1) if has_val else round(r.get("vol", 0.0) / 1e4, 1) for r in sliced]
            vol_label = "成交额 (亿元)" if has_val else "成交量 (万手/万股)"
            last_close = closes[-1]
            change_pct = sliced[-1]["changePct"]
            pe_val = sliced[-1].get("pe") if sliced[-1].get("pe") is not None else item["pe"]
            turnover_str = f"{sliced[-1]['val']:,.1f}亿" if has_val else item["turnover"]
            source_note = (
                f"中证指数有限公司官方历史数据（csindex.com.cn）· 截至 {dates[-1]}"
                if item.get("csiCode")
                else f"腾讯财经官方行情接口（web.ifzq.gtimg.cn）· 截至 {dates[-1]}"
            )
            actual_n = len(dates)
        else:
            actual_n = n
            dates = _trading_dates(n)
            closes, volumes = _generate_price_series(item["id"], item["last"], n, item["vol"], item["drift"])
            vol_label = "相对成交量指数"
            last_close = item["last"]
            change_pct = item["changePct"]
            pe_val = item["pe"]
            turnover_str = item["turnover"]
            source_note = "离线演示数据（联网后自动切换官方数据源）"

        period_change = ((closes[-1] - closes[0]) / closes[0]) * 100.0 if closes[0] else 0.0
        ma20 = [
            round(sum(closes[max(0, i - 19): i + 1]) / len(closes[max(0, i - 19): i + 1]), 2)
            for i in range(actual_n)
        ]
        return {
            "domain": "macro",
            "domainLabel": "宏观",
            "category": "indices",
            "categoryLabel": "指数走势",
            "id": item["id"],
            "title": item["name"],
            "code": item["code"],
            "subtitle": f"日频官方收盘走势与 20 日均线 · 成交额 {turnover_str}",
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": source_note,
            "kpis": [
                {"label": "最新点位", "value": f"{last_close:,.2f}", "tone": "up" if change_pct >= 0 else "down"},
                {"label": "日涨跌幅", "value": _format_signed_pct(change_pct), "tone": "up" if change_pct >= 0 else "down"},
                {"label": f"{range_key} 区间涨跌", "value": _format_signed_pct(period_change), "tone": "up" if period_change >= 0 else "down"},
                {"label": "PE-TTM", "value": f"{pe_val}", "tone": "neutral"},
                {"label": "最新交易日", "value": dates[-1], "tone": "neutral"},
            ],
            "chart": {
                "type": "line-volume",
                "dates": dates,
                "series": [
                    {"name": item["name"], "data": closes, "type": "line"},
                    {"name": "MA20", "data": ma20, "type": "line", "dashed": True},
                ],
                "volumes": volumes,
                "unit": "点",
            },
            "summary": f"{item['name']}（{item['code']}）截至 {dates[-1]} 收盘点位 {last_close:,.2f}，单日变动 {_format_signed_pct(change_pct)}，近 {range_key} 区间变动 {_format_signed_pct(period_change)}。",
            "table": {
                "columns": ["日期", "收盘点位", "20日均线", vol_label],
                "rows": [[dates[i], f"{closes[i]:,.2f}", f"{ma20[i]:,.2f}", f"{volumes[i]:,.1f}"] for i in range(actual_n - 1, max(-1, actual_n - 11), -1)],
            },
        }

    def _detail_macro_margin(self, item_id: str, range_key: str) -> dict[str, Any]:
        item = next((x for x in MACRO_MARGIN if x["id"] == item_id), None)
        if not item:
            raise KeyError("未找到该两融指标。")
        n = RANGE_POINTS[range_key]
        raw_series = self.live_market.get_margin_series()

        if len(raw_series) >= 2:
            sliced = raw_series[-n:] if range_key != "ALL" else raw_series
            dates = [r["date"] for r in sliced]
            actual_n = len(dates)
            if item_id == "margin-total":
                balances = [r["rzrq"] for r in sliced]
                net_flows = [0.0] + [round(balances[i] - balances[i - 1], 2) for i in range(1, actual_n)]
                ratio_val = f"占流通市值 {sliced[-1]['ratio']:.2f}%"
            elif item_id == "margin-buy":
                balances = [r["rzye"] for r in sliced]
                net_flows = [r["rzjme"] for r in sliced]
                ratio_val = f"最新净买入 {'+' if sliced[-1]['rzjme'] >= 0 else ''}{sliced[-1]['rzjme']:.2f}亿"
            elif item_id == "margin-short":
                balances = [r["rqye"] for r in sliced]
                net_flows = [0.0] + [round(balances[i] - balances[i - 1], 2) for i in range(1, actual_n)]
                rq_pct = (sliced[-1]["rqye"] / sliced[-1]["rzrq"] * 100.0) if sliced[-1]["rzrq"] else 0.0
                ratio_val = f"占两融 {rq_pct:.2f}%"
            else:
                balances = [r["ratio"] for r in sliced]
                net_flows = [0.0] + [round(balances[i] - balances[i - 1], 3) for i in range(1, actual_n)]
                ratio_val = f"两融余额 {sliced[-1]['rzrq']:,.1f}亿"
            latest_val = balances[-1]
            latest_delta = net_flows[-1]
            net_flow_str = f"{'+' if latest_delta >= 0 else ''}{latest_delta:.2f}{item['unit']}"
            source_note = f"沪深北交易所官方两融披露（东方财富数据中心 RPTA_RZRQ_LSHJ）· 截至 {dates[-1]}"
        else:
            actual_n = n
            dates = _trading_dates(n)
            balances, _ = _generate_price_series(item["id"], item["last"], n, volatility=0.008, drift=0.0005)
            net_flows = [0.0] + [round(balances[i] - balances[i - 1], 2) for i in range(1, n)]
            latest_val = item["last"]
            latest_delta = net_flows[-1]
            net_flow_str = item["netFlow"]
            ratio_val = item["ratio"]
            source_note = "离线演示数据（联网后自动切换交易所官方两融数据）"

        period_delta = round(balances[-1] - balances[0], 2)
        return {
            "domain": "macro",
            "domainLabel": "宏观",
            "category": "margin",
            "categoryLabel": "两融资金",
            "id": item["id"],
            "title": item["name"],
            "code": item["code"],
            "subtitle": f"沪深北三市杠杆资金规模与单日净变动 · {ratio_val}",
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": source_note,
            "kpis": [
                {"label": "最新数值", "value": f"{latest_val:,.2f}{item['unit']}", "tone": "up" if latest_delta >= 0 else "down"},
                {"label": "单日变动", "value": net_flow_str, "tone": "up" if latest_delta >= 0 else "down"},
                {"label": f"{range_key} 累计变动", "value": f"{'+' if period_delta >= 0 else ''}{period_delta:,.2f}{item['unit']}", "tone": "up" if period_delta >= 0 else "down"},
                {"label": "结构占比", "value": ratio_val, "tone": "neutral"},
            ],
            "chart": {
                "type": "dual-axis",
                "dates": dates,
                "lineName": f"{item['name']} ({item['unit']})",
                "lineData": balances,
                "barName": f"单日净变动 ({item['unit']})",
                "barData": net_flows,
                "unit": item["unit"],
            },
            "summary": item["desc"],
            "table": {
                "columns": ["交易日", f"余额/数值 ({item['unit']})", f"单日净变动 ({item['unit']})"],
                "rows": [
                    [dates[i], f"{balances[i]:,.2f}", f"{'+' if net_flows[i] >= 0 else ''}{net_flows[i]:.2f}"]
                    for i in range(actual_n - 1, max(-1, actual_n - 11), -1)
                ],
            },
        }

    def _detail_macro_indicator(self, item_id: str, range_key: str) -> dict[str, Any]:
        item = next((x for x in MACRO_INDICATORS if x["id"] == item_id), None)
        if not item:
            raise KeyError("未找到该宏观指标。")
        n = MACRO_RANGE_MONTHS.get(range_key, 12)
        macro = self.live_market.get_macro_data()

        dates: list[str] = []
        s1: list[float] = []
        s2: list[float] = []
        source_note = "离线演示数据（联网后自动切换国家统计局/央行/中债官方数据）"
        extra_kpis: list[dict[str, str]] = []
        subtitle = "月度官方宏观经济指标时间序列"
        period_col = "月份"

        if item_id == "cpi-ppi" and macro.get("cpiPpi"):
            rows = macro["cpiPpi"][-n:]
            dates = [r["date"] for r in rows]
            s1 = [r["cpi"] for r in rows]
            s2 = [r["ppi"] for r in rows]
            source_note = f"国家统计局官方月度数据（东方财富数据中心 RPT_ECONOMY_CPI/PPI）· 截至 {dates[-1]}"
        elif item_id == "pmi" and macro.get("pmi"):
            rows = macro["pmi"][-n:]
            dates = [r["date"] for r in rows]
            s1 = [r["mfg"] for r in rows]
            s2 = [r["nonMfg"] for r in rows]
            source_note = f"国家统计局官方月度数据（东方财富数据中心 RPT_ECONOMY_PMI）· 截至 {dates[-1]}"
        elif item_id == "tsf-m2" and macro.get("m2M1"):
            rows = macro["m2M1"][-n:]
            dates = [r["date"] for r in rows]
            s1 = [r["m2"] for r in rows]
            s2 = [r["m1"] for r in rows]
            source_note = f"中国人民银行官方货币供应数据（东方财富数据中心 RPT_ECONOMY_CURRENCY_SUPPLY）· 截至 {dates[-1]}"
        elif item_id == "yield-10y" and macro.get("bondYield"):
            day_n = RANGE_POINTS.get(range_key, 130)
            rows = macro["bondYield"][-day_n:]
            dates = [r["date"] for r in rows]
            s1 = [r["y10"] for r in rows]
            s2 = [r["y2"] if r["y2"] is not None else r["y10"] for r in rows]
            subtitle = "日频中债国债到期收益率曲线（10年期 vs 2年期）"
            period_col = "交易日"
            source_note = f"中债估值中心官方国债收益率（东方财富数据中心 RPTA_WEB_TREASURYYIELD）· 截至 {dates[-1]}"
            lpr = macro.get("latestLpr")
            if lpr and lpr.get("lpr1y") is not None:
                extra_kpis.append({"label": "1Y / 5Y LPR", "value": f"{lpr['lpr1y']:.2f}% / {lpr['lpr5y']:.2f}%", "tone": "neutral"})

        if not dates:
            dates = _monthly_dates(n)
            s1 = [
                round(item["primary"] + math.sin((i - n) / 3.2) * (0.45 if abs(item["primary"]) < 15 else 1.2) + _seed_float(f"{item['id']}:1", i) * 0.25, 2)
                for i in range(n)
            ]
            s1[-1] = item["primary"]
            s2 = [
                round(item["secondary"] + math.cos((i - n) / 3.5) * (0.55 if abs(item["secondary"]) < 15 else 1.4) + _seed_float(f"{item['id']}:2", i) * 0.25, 2)
                for i in range(n)
            ]
            s2[-1] = item["secondary"]

        actual_n = len(dates)
        return {
            "domain": "macro",
            "domainLabel": "宏观",
            "category": "indicators",
            "categoryLabel": "宏观指标",
            "id": item["id"],
            "title": item["name"],
            "code": item["code"],
            "subtitle": subtitle,
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": source_note,
            "kpis": [
                {"label": item["primaryName"], "value": f"{s1[-1]:.2f}", "tone": "neutral"},
                {"label": item["secondaryName"], "value": f"{s2[-1]:.2f}", "tone": "neutral"},
                {"label": "最新期数", "value": dates[-1], "tone": "neutral"},
                *extra_kpis,
            ],
            "chart": {
                "type": "multi-line",
                "dates": dates,
                "series": [
                    {"name": item["primaryName"], "data": s1},
                    {"name": item["secondaryName"], "data": s2},
                ],
                "markLineValue": 50.0 if item["id"] == "pmi" else (0.0 if item["id"] == "cpi-ppi" else None),
                "markLineLabel": "荣枯线 50" if item["id"] == "pmi" else ("零轴" if item["id"] == "cpi-ppi" else ""),
            },
            "summary": item["desc"],
            "table": {
                "columns": [period_col, item["primaryName"], item["secondaryName"]],
                "rows": [[dates[i], f"{s1[i]:.2f}", f"{s2[i]:.2f}"] for i in range(actual_n - 1, max(-1, actual_n - 13), -1)],
            },
        }

    def _detail_micro_industry(self, item_id: str, range_key: str) -> dict[str, Any]:
        item = next((x for x in MICRO_INDUSTRIES if x["id"] == item_id), None)
        if not item:
            raise KeyError("未找到该行业。")
        n = RANGE_POINTS[range_key]

        sec_series = self.live_market.get_csindex_series(item["csiCode"])
        bench_series = self.live_market.get_csindex_series("000300")
        if sec_series and bench_series:
            bench_map = {r["date"]: r["close"] for r in bench_series}
            aligned = [r for r in sec_series if r["date"] in bench_map]
            sliced = aligned[-n:] if range_key != "ALL" else aligned[-260:]
            dates = [r["date"] for r in sliced]
            sector_pts = [r["close"] for r in sliced]
            bench_pts = [bench_map[r["date"]] for r in sliced]
            actual_n = len(dates)
            last_close = sector_pts[-1]
            change_pct = sliced[-1]["changePct"]
            pe_val = sliced[-1].get("pe") if sliced[-1].get("pe") is not None else item["pe"]
            source_note = f"中证指数有限公司官方行业指数（{item['csiCode']} vs 000300 · csindex.com.cn）· 截至 {dates[-1]}"
        else:
            actual_n = n
            dates = _trading_dates(n)
            sector_pts, _ = _generate_price_series(item["id"], item["last"], n, volatility=0.017, drift=0.0006)
            bench_pts, _ = _generate_price_series("csi300-bench", 3942.18, n, volatility=0.011, drift=0.0003)
            last_close = item["last"]
            change_pct = item["changePct"]
            pe_val = item["pe"]
            source_note = "离线演示数据（联网后自动切换中证指数官方行业数据）"

        sector_rel = [round(((v / sector_pts[0]) - 1.0) * 100.0, 2) for v in sector_pts]
        bench_rel = [round(((v / bench_pts[0]) - 1.0) * 100.0, 2) for v in bench_pts]
        excess = round(sector_rel[-1] - bench_rel[-1], 2)
        return {
            "domain": "micro",
            "domainLabel": "微观",
            "category": "industries",
            "categoryLabel": "行业概览",
            "id": item["id"],
            "title": item["name"],
            "code": item["code"],
            "subtitle": f"中证官方行业指数相对沪深300（000300）累计收益走势 · 截至 {dates[-1]}",
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": source_note,
            "kpis": [
                {"label": "行业指数", "value": f"{last_close:,.2f}", "tone": "up" if change_pct >= 0 else "down"},
                {"label": "日涨跌幅", "value": _format_signed_pct(change_pct), "tone": "up" if change_pct >= 0 else "down"},
                {"label": f"{range_key} 超额收益", "value": _format_signed_pct(excess), "tone": "up" if excess >= 0 else "down"},
                {"label": "PE-TTM", "value": f"{pe_val}", "tone": "neutral"},
                {"label": "最新交易日", "value": dates[-1], "tone": "neutral"},
            ],
            "chart": {
                "type": "multi-line",
                "dates": dates,
                "series": [
                    {"name": f"{item['name']} 累计涨跌 (%)", "data": sector_rel},
                    {"name": "沪深300 基准 (%)", "data": bench_rel, "dashed": True},
                ],
                "markLineValue": 0.0,
                "markLineLabel": "0%",
            },
            "summary": item["summary"],
            "table": {
                "columns": ["交易日", "行业指数", "行业累计涨跌", "沪深300基准", "超额收益"],
                "rows": [
                    [
                        dates[i],
                        f"{sector_pts[i]:,.2f}",
                        _format_signed_pct(sector_rel[i]),
                        _format_signed_pct(bench_rel[i]),
                        _format_signed_pct(sector_rel[i] - bench_rel[i]),
                    ]
                    for i in range(actual_n - 1, max(-1, actual_n - 11), -1)
                ],
            },
        }

    def _detail_micro_rotation(self, item_id: str, range_key: str) -> dict[str, Any]:
        item = next((x for x in MICRO_ROTATION if x["id"] == item_id), None)
        if not item:
            raise KeyError("未找到该轮动视图。")
        lookback = {"rot-5d": 5, "rot-20d": 20, "rot-60d": 60}.get(item_id, 20)
        live_sectors = self._compute_live_rotation_sectors(lookback)
        if live_sectors:
            sectors = live_sectors
            flow_col = "日均成交额 (亿元)"
            top_flow_label = "成交额居首"
            source_note = "中证指数有限公司官方行业指数实时区间统计（csindex.com.cn）"
        else:
            sectors = item["sectors"]
            flow_col = "主力净流入 (亿元)"
            top_flow_label = "主力净流入居首"
            source_note = "离线演示数据（联网后自动切换中证行业指数统计）"

        top_flow = max(sectors, key=lambda x: x[2])
        return {
            "domain": "micro",
            "domainLabel": "微观",
            "category": "rotation",
            "categoryLabel": "板块轮动",
            "id": item["id"],
            "title": item["name"],
            "code": item["code"],
            "subtitle": f"{item['periodLabel']} 官方中证行业指数涨跌幅与活跃度对比",
            "range": range_key,
            "supportsRange": False,
            "dataSourceNote": source_note,
            "kpis": [
                {"label": "领涨行业", "value": f"{sectors[0][0]} ({_format_signed_pct(sectors[0][1])})", "tone": "up"},
                {"label": "领跌行业", "value": f"{sectors[-1][0]} ({_format_signed_pct(sectors[-1][1])})", "tone": "down"},
                {"label": top_flow_label, "value": f"{top_flow[0]} ({top_flow[2]:,.1f}亿)", "tone": "up"},
            ],
            "chart": {
                "type": "sector-bar",
                "categories": [s[0] for s in sectors],
                "values": [s[1] for s in sectors],
                "flows": [s[2] for s in sectors],
            },
            "summary": f"{item['periodLabel']}内核心行业轮动分化，领涨方向为 {sectors[0][0]}（{_format_signed_pct(sectors[0][1])}），相对偏弱方向为 {sectors[-1][0]}（{_format_signed_pct(sectors[-1][1])}）。",
            "table": {
                "columns": ["行业板块", "区间涨跌幅", flow_col, "PE-TTM"],
                "rows": [
                    [s[0], _format_signed_pct(s[1]), f"{s[2]:,.1f}", f"{s[3]:.1f}"]
                    for s in sectors
                ],
            },
        }

    def _detail_micro_report(self, item_id: str, range_key: str) -> dict[str, Any]:
        rep = next((x for x in MICRO_REPORTS if x["id"] == item_id), None)
        if not rep:
            raise KeyError("未找到该行业研报。")
        linked = self._detail_micro_industry(rep["linkedIndustry"], range_key)
        return {
            "domain": "micro",
            "domainLabel": "微观",
            "category": "reports",
            "categoryLabel": "行业研报",
            "id": rep["id"],
            "title": rep["name"],
            "code": rep["code"],
            "subtitle": f"{rep['tag']} · 观点：{rep['rating']} · 关联官方行业指数表现",
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": f"研报观点摘要 + {linked['dataSourceNote']}",
            "kpis": [
                {"label": "研究评级", "value": rep["rating"], "tone": "up"},
                {"label": "所属赛道", "value": rep["tag"], "tone": "neutral"},
                {"label": "核心指标", "value": rep["last"], "tone": "neutral"},
            ],
            "chart": linked["chart"],
            "summary": rep["summary"],
            "highlights": rep["highlights"],
            "table": linked["table"],
        }

    def _detail_my_stock(self, item_id: str, range_key: str, freq: str = "day") -> dict[str, Any]:
        portfolio = self.portfolio_store.load()
        raw_stock = next((x for x in portfolio["stocks"] if x["id"] == item_id), None)
        if not raw_stock:
            raise KeyError("未找到该持有股票。")
        stock = dict(raw_stock)
        norm_freq = freq if freq in ("day", "week", "month") else "day"
        freq_label = FREQ_LABELS[norm_freq]
        ccy_sym, ccy_unit = _stock_currency(stock["code"])
        n = RANGE_POINTS[range_key]

        daily_series = self.live_market.get_stock_series(stock["code"], freq="day")
        if daily_series:
            stock["currentPrice"] = daily_series[-1]["close"]
            stock["dailyChangePct"] = daily_series[-1]["changePct"]

        live_series = (
            daily_series
            if norm_freq == "day"
            else self.live_market.get_stock_series(stock["code"], freq=norm_freq)
        )
        if live_series:
            sliced = _slice_series_by_range(live_series, range_key)
            dates = [r["date"] for r in sliced]
            closes = [r["close"] for r in sliced]
            period_changes = [r.get("changePct", 0.0) for r in sliced]
            volumes = [round(r.get("vol", 0.0) / 1e4, 2) for r in sliced]
            actual_n = len(dates)
            if not daily_series:
                stock["currentPrice"] = closes[-1]
                stock["dailyChangePct"] = sliced[-1]["changePct"]
            vol_col = "成交量 (万手/万股)"
            source_note = (
                f"持仓来自本地 data/portfolio.json · 行情来自腾讯财经前复权{freq_label}（web.ifzq.gtimg.cn）· "
                f"{dates[0]} 至 {dates[-1]}（共 {actual_n} 根{freq_label}）"
            )
        else:
            actual_n = n
            dates = _trading_dates(n)
            closes, volumes = _generate_price_series(stock["code"], stock["currentPrice"], n, volatility=0.019, drift=0.0005)
            period_changes = [
                round(((closes[i] - closes[i - 1]) / closes[i - 1]) * 100.0, 2) if i > 0 and closes[i - 1] else 0.0
                for i in range(actual_n)
            ]
            vol_col = "成交活跃度"
            source_note = f"持仓来自本地 data/portfolio.json · 离线演示{freq_label}曲线"

        market_val = stock["shares"] * stock["currentPrice"]
        cost_val = stock["shares"] * stock["costPrice"]
        pnl = market_val - cost_val
        pnl_pct = (pnl / cost_val) * 100.0 if cost_val else 0.0
        daily_pnl = market_val * (stock.get("dailyChangePct", 0.0) / 100.0)
        period_ret = ((closes[-1] - closes[0]) / closes[0]) * 100.0 if len(closes) >= 2 and closes[0] > 0 else None

        def _fmt_money(v: float) -> str:
            av = abs(v)
            sign = "-" if v < 0 else ""
            if av >= 1e8:
                return f"{sign}{ccy_sym}{av / 1e8:.2f}亿"
            if av >= 1e4:
                return f"{sign}{ccy_sym}{av / 1e4:.2f}万"
            return f"{sign}{ccy_sym}{av:,.2f}"

        dec = _stock_price_decimals(stock["code"], stock["currentPrice"])
        kpis = [
            {"label": "最新价", "value": f"{ccy_sym}{stock['currentPrice']:.{dec}f}", "tone": "up" if stock["dailyChangePct"] >= 0 else "down"},
            {"label": "日涨跌幅", "value": _format_signed_pct(stock["dailyChangePct"]), "tone": "up" if stock["dailyChangePct"] >= 0 else "down"},
            {"label": "持仓市值", "value": _fmt_money(market_val), "tone": "neutral"},
            {"label": "累计盈亏", "value": f"{'+' if pnl >= 0 else ''}{_fmt_money(pnl)} ({_format_signed_pct(pnl_pct)})", "tone": "up" if pnl >= 0 else "down"},
            {"label": "估算当日盈亏", "value": f"{'+' if daily_pnl >= 0 else ''}{_fmt_money(daily_pnl)}", "tone": "up" if daily_pnl >= 0 else "down"},
        ]
        if period_ret is not None:
            kpis.append({
                "label": f"区间涨跌 ({range_key}·{freq_label})",
                "value": _format_signed_pct(period_ret),
                "tone": "up" if period_ret >= 0 else "down",
            })

        trade_markers = _resolve_trade_markers(
            stock.get("trades"),
            dates,
            norm_freq,
            stock["currentPrice"],
            ccy_sym,
        )

        return {
            "domain": "mine",
            "domainLabel": "我的",
            "category": "stocks",
            "categoryLabel": "持有股票",
            "id": stock["id"],
            "title": stock["name"],
            "code": stock["code"],
            "subtitle": f"{stock.get('sector', '股票')} · 持仓 {stock['shares']:g} 股 · 成本 {ccy_sym}{stock['costPrice']:.{dec}f} · 当前周期：{freq_label} ({range_key})",
            "range": range_key,
            "freq": norm_freq,
            "supportsRange": True,
            "supportsFreq": True,
            "supportsLongRange": True,
            "dataSourceNote": source_note,
            "holding": stock,
            "kpis": kpis,
            "chart": {
                "type": "line-volume",
                "dates": dates,
                "series": [{"name": f"{stock['name']} {freq_label}收盘价", "data": closes, "type": "line"}],
                "volumes": volumes,
                "markLineValue": stock["costPrice"],
                "markLineLabel": f"持仓成本 {ccy_sym}{stock['costPrice']:.{dec}f}",
                "tradeMarkers": trade_markers,
                "unit": ccy_unit,
            },
            "summary": stock.get("notes") or f"{stock['name']} 当前持仓 {stock['shares']:g} 股，成本价 {ccy_sym}{stock['costPrice']:.{dec}f}，最新价 {ccy_sym}{stock['currentPrice']:.{dec}f}。",
            "table": {
                "columns": ["日期", f"{freq_label}收盘价 ({ccy_sym})", f"{freq_label}涨跌幅", "相对成本盈亏", vol_col],
                "rows": [
                    [
                        dates[i],
                        f"{closes[i]:.{dec}f}",
                        _format_signed_pct(period_changes[i]),
                        _format_signed_pct(((closes[i] - stock["costPrice"]) / stock["costPrice"]) * 100.0),
                        f"{volumes[i]:,.2f}",
                    ]
                    for i in range(actual_n - 1, max(-1, actual_n - 11), -1)
                ],
            },
        }

    def _detail_my_fund(self, item_id: str, range_key: str) -> dict[str, Any]:
        portfolio = self.portfolio_store.load()
        raw_fund = next((x for x in portfolio["funds"] if x["id"] == item_id), None)
        if not raw_fund:
            raise KeyError("未找到该持有基金。")
        fund = dict(raw_fund)
        n = RANGE_POINTS[range_key]

        live_series, live_src = self.live_market.get_fund_series(fund["code"])
        if live_series:
            sliced = live_series[-n:] if range_key != "ALL" else live_series
            dates = [r["date"] for r in sliced]
            navs = [r["nav"] for r in sliced]
            actual_n = len(dates)
            fund["currentNav"] = navs[-1]
            fund["dailyChangePct"] = sliced[-1]["changePct"]
            source_note = f"持仓来自本地 data/portfolio.json · {live_src} · 截至 {dates[-1]}"
        else:
            actual_n = n
            dates = _trading_dates(n)
            navs, _ = _generate_price_series(fund["code"], fund["currentNav"], n, volatility=0.011, drift=0.0004)
            source_note = "持仓来自本地 data/portfolio.json · 离线演示净值曲线"

        market_val = fund["shares"] * fund["currentNav"]
        cost_val = fund["shares"] * fund["costNav"]
        pnl = market_val - cost_val
        pnl_pct = (pnl / cost_val) * 100.0 if cost_val else 0.0
        return {
            "domain": "mine",
            "domainLabel": "我的",
            "category": "funds",
            "categoryLabel": "持有基金",
            "id": fund["id"],
            "title": fund["name"],
            "code": fund["code"],
            "subtitle": f"{fund.get('category', '基金')} · 持有 {fund['shares']:,.0f} 份 · 成本净值 {fund['costNav']:.4f}",
            "range": range_key,
            "supportsRange": True,
            "dataSourceNote": source_note,
            "holding": fund,
            "kpis": [
                {"label": "最新净值", "value": f"{fund['currentNav']:.4f}", "tone": "up" if fund["dailyChangePct"] >= 0 else "down"},
                {"label": "日涨跌幅", "value": _format_signed_pct(fund["dailyChangePct"]), "tone": "up" if fund["dailyChangePct"] >= 0 else "down"},
                {"label": "持仓市值", "value": _format_currency(market_val), "tone": "neutral"},
                {"label": "累计收益", "value": f"{'+' if pnl >= 0 else ''}{_format_currency(pnl)} ({_format_signed_pct(pnl_pct)})", "tone": "up" if pnl >= 0 else "down"},
                {"label": "管理费率", "value": f"{fund.get('feeRate', 0.5):.2f}%", "tone": "neutral"},
            ],
            "chart": {
                "type": "multi-line",
                "dates": dates,
                "series": [{"name": "单位净值", "data": navs}],
                "markLineValue": fund["costNav"],
                "markLineLabel": f"持仓成本 {fund['costNav']:.4f}",
            },
            "summary": fund.get("notes") or f"{fund['name']} 持有 {fund['shares']:,.0f} 份，成本净值 {fund['costNav']:.4f}，最新净值 {fund['currentNav']:.4f}。",
            "table": {
                "columns": ["日期", "单位净值", "相对成本收益"],
                "rows": [
                    [dates[i], f"{navs[i]:.4f}", _format_signed_pct(((navs[i] - fund["costNav"]) / fund["costNav"]) * 100.0)]
                    for i in range(actual_n - 1, max(-1, actual_n - 11), -1)
                ],
            },
        }

    def _compute_portfolio_totals(self, portfolio: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        stock_val = sum(s["shares"] * s["currentPrice"] for s in portfolio["stocks"])
        stock_cost = sum(s["shares"] * s["costPrice"] for s in portfolio["stocks"])
        fund_val = sum(f["shares"] * f["currentNav"] for f in portfolio["funds"])
        fund_cost = sum(f["shares"] * f["costNav"] for f in portfolio["funds"])
        total_val = stock_val + fund_val
        total_cost = stock_cost + fund_cost
        total_pnl = total_val - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100.0) if total_cost > 0 else 0.0
        daily_pnl = sum(s["shares"] * s["currentPrice"] * (s.get("dailyChangePct", 0.0) / 100.0) for s in portfolio["stocks"]) + sum(
            f["shares"] * f["currentNav"] * (f.get("dailyChangePct", 0.0) / 100.0) for f in portfolio["funds"]
        )
        daily_pnl_pct = (daily_pnl / total_val * 100.0) if total_val > 0 else 0.0
        return {
            "stockValue": stock_val,
            "fundValue": fund_val,
            "totalValue": total_val,
            "totalCost": total_cost,
            "totalPnl": total_pnl,
            "totalPnlPct": total_pnl_pct,
            "dailyPnl": daily_pnl,
            "dailyPnlPct": daily_pnl_pct,
            "stockWeight": (stock_val / total_val * 100.0) if total_val > 0 else 0.0,
            "fundWeight": (fund_val / total_val * 100.0) if total_val > 0 else 0.0,
        }

    def _detail_my_overview(self, item_id: str, range_key: str) -> dict[str, Any]:
        portfolio = self._enrich_portfolio(self.portfolio_store.load())
        totals = self._compute_portfolio_totals(portfolio)
        slices = []
        rows = []
        for s in portfolio["stocks"]:
            val = s["shares"] * s["currentPrice"]
            cost = s["shares"] * s["costPrice"]
            pnl = val - cost
            slices.append({"name": f"{s['name']} (股)", "value": round(val, 2)})
            rows.append([s["name"], s["code"], "股票", _format_currency(val), f"{(val / totals['totalValue'] * 100) if totals['totalValue'] else 0:.1f}%", _format_signed_pct((pnl / cost * 100) if cost else 0)])
        for f in portfolio["funds"]:
            val = f["shares"] * f["currentNav"]
            cost = f["shares"] * f["costNav"]
            pnl = val - cost
            slices.append({"name": f"{f['name']} (基)", "value": round(val, 2)})
            rows.append([f["name"], f["code"], "基金", _format_currency(val), f"{(val / totals['totalValue'] * 100) if totals['totalValue'] else 0:.1f}%", _format_signed_pct((pnl / cost * 100) if cost else 0)])

        if item_id == "portfolio-allocation":
            chart = {
                "type": "pie",
                "title": "标的仓位占比",
                "slices": sorted(slices, key=lambda x: x["value"], reverse=True),
            }
            title = "资产与行业分布"
        else:
            chart = {
                "type": "pie",
                "title": "大类资产分布（股票 vs 基金）",
                "slices": [
                    {"name": "持有股票", "value": round(totals["stockValue"], 2)},
                    {"name": "持有基金", "value": round(totals["fundValue"], 2)},
                ],
            }
            title = "我的资产总览"

        return {
            "domain": "mine",
            "domainLabel": "我的",
            "category": "overview",
            "categoryLabel": "持仓总览",
            "id": item_id,
            "title": title,
            "code": "PORTFOLIO",
            "subtitle": f"股票占比 {totals['stockWeight']:.1f}% · 基金占比 {totals['fundWeight']:.1f}%",
            "range": range_key,
            "supportsRange": False,
            "dataSourceNote": "持仓来自本地 data/portfolio.json · 估值基于腾讯财经与天天基金网最新官方行情/净值实时汇总",
            "kpis": [
                {"label": "总资产估值", "value": _format_currency(totals["totalValue"]), "tone": "neutral"},
                {"label": "累计盈亏", "value": f"{'+' if totals['totalPnl'] >= 0 else ''}{_format_currency(totals['totalPnl'])}", "tone": "up" if totals["totalPnl"] >= 0 else "down"},
                {"label": "累计收益率", "value": _format_signed_pct(totals["totalPnlPct"]), "tone": "up" if totals["totalPnlPct"] >= 0 else "down"},
                {"label": "估算当日盈亏", "value": f"{'+' if totals['dailyPnl'] >= 0 else ''}{_format_currency(totals['dailyPnl'])}", "tone": "up" if totals["dailyPnl"] >= 0 else "down"},
            ],
            "chart": chart,
            "summary": f"当前组合总资产 {_format_currency(totals['totalValue'])}，其中股票 {_format_currency(totals['stockValue'])}（{totals['stockWeight']:.1f}%），基金 {_format_currency(totals['fundValue'])}（{totals['fundWeight']:.1f}%）。",
            "table": {
                "columns": ["名称", "代码", "类型", "持仓市值", "仓位占比", "累计盈亏"],
                "rows": rows,
            },
        }
