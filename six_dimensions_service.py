"""Six-Dimension Market Analysis service backed by authoritative official live data.

All 6 dimensions, the composite radar scores, and every textual evaluation are
computed dynamically from official live datasets:
  1. 估值 (Valuation): CSIndex 000985 full-history PE-TTM & percentile
  2. 政策周期 (Policy Cycle): ChinaBond 10Y/2Y Treasury yields & PBOC LPR
  3. 经济周期 (Economic Cycle): NBS official PMI / PPI / CPI & CSIndex 000985
  4. 资产比价 (Asset Comparison): CSIndex 000985 10Y ERP (vs daily 10Y ChinaBond) & 10Y Dividend Yield
  5. 资金面 (Liquidity / Sentiment): SSE/SZSE/BSE official margin balance & daily net margin buy
  6. 技术面 (Technical Trend): CSIndex 000985 daily candlestick & MA5/MA10/MA20/MA60
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from csindex_service import build_csi_index_detail, load_csindex_bundle
from live_market_service import LiveMarketService

CST = timezone(timedelta(hours=8))


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _rolling_ma(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    acc = 0.0
    for i, v in enumerate(values):
        acc += v
        if i >= window:
            acc -= values[i - window]
        if i + 1 >= window:
            out.append(round(acc / window, 2))
        else:
            out.append(None)
    return out


def _fmt_signed(val: float, digits: int = 2, suffix: str = "") -> str:
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.{digits}f}{suffix}"


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _compute_stats_slice(sa: dict[str, Any], metric_key: str, period_key: str) -> dict[str, Any]:
    """Slice statsAnalysis (ALL or 10Y) and compute Wind-consistent percentile & std stats."""
    all_dates: list[str] = sa["dates"]
    all_closes: list[float] = sa["closes"]
    metric_obj = sa["metrics"][metric_key]
    all_vals: list[float | None] = metric_obj["data"]
    higher_is_risk = bool(metric_obj.get("higherIsRisk", True))

    cutoff = ""
    if period_key == "10Y" and all_dates:
        y = int(all_dates[-1][:4]) - 10
        cutoff = f"{y:04d}{all_dates[-1][4:]}"

    dates: list[str] = []
    values: list[float] = []
    closes: list[float] = []
    for dt, val, cl in zip(all_dates, all_vals, all_closes):
        if cutoff and dt < cutoff:
            continue
        if val is None:
            continue
        dates.append(dt)
        values.append(round(float(val), 2))
        closes.append(round(float(cl), 2))

    if not values:
        return {"dates": [], "values": [], "indexClose": [], "stats": {}, "higherIsRisk": higher_is_risk}

    cur = values[-1]
    sv = sorted(values)
    n = len(sv)
    mean_v = sum(values) / n
    var_v = sum((x - mean_v) ** 2 for x in values) / n
    std_v = var_v ** 0.5
    less_eq = sum(1 for x in values if x <= cur)
    pct = round((less_eq / n) * 100.0, 2)
    q20 = round(_quantile(sv, 0.20), 2)
    q50 = round(_quantile(sv, 0.50), 2)
    q80 = round(_quantile(sv, 0.80), 2)

    stats = {
        "current": round(cur, 2),
        "percentile": pct,
        "danger": q80 if higher_is_risk else q20,
        "median": q50,
        "opportunity": q20 if higher_is_risk else q80,
        "max": round(sv[-1], 2),
        "mean": round(mean_v, 2),
        "min": round(sv[0], 2),
        "stdPlus1": round(mean_v + std_v, 2),
        "stdMinus1": round(mean_v - std_v, 2),
        "zScore": round((cur - mean_v) / std_v, 2) if std_v > 1e-9 else 0.0,
    }
    if metric_key == "erp":
        stats["earningsYield"] = round(float(sa.get("latestEarningsYield") or 0.0), 2)
        stats["bondYield10Y"] = round(float(sa.get("bond10y") or 1.56), 2)

    return {
        "dates": dates,
        "values": values,
        "indexClose": closes,
        "stats": stats,
        "higherIsRisk": higher_is_risk,
    }


def _build_valuation_dim(stats_000985: dict[str, Any], latest_close: float) -> dict[str, Any]:
    pe_all = _compute_stats_slice(stats_000985, "pe", "ALL")
    dy_10y = _compute_stats_slice(stats_000985, "dy", "10Y")
    st = pe_all["stats"]
    pe_cur = float(st["current"])
    pe_pct = float(st["percentile"])
    pe_opp = float(st["opportunity"])
    pe_med = float(st["median"])
    pe_dgr = float(st["danger"])
    pe_z = float(st["zScore"])
    dy_cur = float(dy_10y["stats"]["current"])
    dy_pct = float(dy_10y["stats"]["percentile"])

    # Lower PE percentile => higher valuation attractiveness score
    score = round(_clamp(100.0 - pe_pct, 10.0, 95.0), 1)
    if pe_pct <= 25.0:
        short_status = f"偏低 {pe_pct:.1f}%"
        signal = "偏多"
        level_desc = "历史较低区间，中长期赔率相对有利"
    elif pe_pct <= 40.0:
        short_status = f"适中偏低 {pe_pct:.1f}%"
        signal = "偏多"
        level_desc = "历史中低区间，估值具备一定安全边际"
    elif pe_pct < 60.0:
        short_status = f"中性 {pe_pct:.1f}%"
        signal = "中性"
        level_desc = "历史中性区间，整体处于不贵不便宜的平衡状态"
    elif pe_pct < 75.0:
        short_status = f"适中偏高 {pe_pct:.1f}%"
        signal = "偏空"
        level_desc = "历史中高区间，赔率有所收敛"
    else:
        short_status = f"偏高 {pe_pct:.1f}%"
        signal = "偏空"
        level_desc = "历史较高区间，安全边际偏薄，需防范估值消化风险"

    extra_dy_note = ""
    if pe_pct >= 40.0 and dy_pct >= 70.0:
        extra_dy_note = (
            f"值得注意的是，同期中证全指近10年股息率位于 {dy_cur:.2f}%（分位 {dy_pct:.1f}%），"
            f"分红回报视角下的估值压力相对温和，PE-TTM 读数受盈利周期尚未充分释放影响。"
        )
    elif pe_pct <= 40.0 and dy_pct >= 70.0:
        extra_dy_note = (
            f"同时近10年股息率达 {dy_cur:.2f}%（分位 {dy_pct:.1f}%），估值与股息率形成交叉印证。"
        )
    else:
        extra_dy_note = (
            f"同期近10年股息率为 {dy_cur:.2f}%（分位 {dy_pct:.1f}%），可与市盈率指标交叉观察。"
        )

    commentary = (
        f"截至最新交易日，中证全指（000985）市盈率 TTM 为 {pe_cur:.2f} 倍，"
        f"处于上市以来（2005年至今）{pe_pct:.2f}% 分位（机会值 {pe_opp:.2f} 倍、中位数 {pe_med:.2f} 倍、危险值 {pe_dgr:.2f} 倍，Z分数 {pe_z:+.2f}），"
        f"位于{level_desc}。{extra_dy_note}"
        f"估值分位数主要刻画宽基指数的相对赔率区间，而非短期胜率工具——跌破机会值不意味立刻上涨，突破危险值亦未必立即回调，仅用于建立客观的位置坐标系。"
    )

    return {
        "id": "valuation",
        "order": 1,
        "title": "一、估值",
        "subtitle": "中证全指（000985.CSI）上市以来市盈率 TTM 与历史分位结构",
        "radarLabel": "估值",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "PE-TTM", "value": f"{pe_cur:.2f}x"},
            {"label": "上市以来分位", "value": f"{pe_pct:.2f}%"},
            {"label": "中位数 / 机会值", "value": f"{pe_med:.2f} / {pe_opp:.2f}"},
            {"label": "指数点位", "value": f"{latest_close:,.2f}"},
        ],
        "source": "中证指数有限公司官网（000985 历史行情与市盈率）",
        "commentary": commentary,
        "chartType": "statsPe",
        "chartData": {
            "metric": "pe",
            "period": "ALL",
            "currentIndex": latest_close,
            "stats": st,
            "dates": pe_all["dates"],
            "values": pe_all["values"],
            "indexClose": pe_all["indexClose"],
            "higherIsRisk": True,
        },
    }


def _build_policy_dim(macro: dict[str, Any]) -> dict[str, Any]:
    bond_rows = [r for r in (macro.get("bondYield") or []) if r.get("y10") is not None]
    lpr = macro.get("latestLpr") or {}
    recent = bond_rows[-250:] if len(bond_rows) > 250 else bond_rows

    if recent:
        cur = recent[-1]
        first = recent[0]
        y10_cur = float(cur["y10"])
        y10_prev_1y = float(first["y10"])
        chg_bp = round((y10_cur - y10_prev_1y) * 100.0, 1)
        y2_cur = float(cur["y2"]) if cur.get("y2") is not None else None
        spread_bp = round((y10_cur - y2_cur) * 100.0, 1) if y2_cur is not None else None
        latest_date = cur["date"]
        dates = [r["date"] for r in recent]
        y10_vals = [round(float(r["y10"]), 4) for r in recent]
        y2_vals = [round(float(r["y2"]), 4) if r.get("y2") is not None else None for r in recent]
    else:
        y10_cur, y10_prev_1y, chg_bp, y2_cur, spread_bp = 1.56, 1.80, -24.0, 1.18, 38.0
        latest_date = ""
        dates, y10_vals, y2_vals = [], [], []

    # Score reflects monetary/liquidity accommodation from actual ChinaBond 10Y level & 1Y trend
    if y10_cur <= 1.85 and chg_bp <= -8.0:
        score = 92.0
        short_status = "宽松支持"
        signal = "偏多"
        stance_desc = "广谱无风险利率处于历史低位且延续下行，货币流动性环境保持友好"
    elif y10_cur <= 2.25 and chg_bp <= 10.0:
        score = 78.0
        short_status = "偏松支持"
        signal = "偏多"
        stance_desc = "市场利率维持低位运行，货币与流动性环境总体偏支持"
    elif chg_bp <= 25.0 and y10_cur <= 2.75:
        score = 55.0
        short_status = "中性观察"
        signal = "中性"
        stance_desc = "利率处于相对平稳区间，政策处于观察与传导阶段"
    else:
        score = 35.0
        short_status = "边际趋紧"
        signal = "偏空"
        stance_desc = "市场利率中枢上行，流动性边际趋紧，需关注估值端压力"

    lpr_txt = ""
    if lpr.get("lpr1y") is not None and lpr.get("lpr5y") is not None:
        lpr_txt = f"；央行最新 1年期/5年期 LPR 分别为 {lpr['lpr1y']:.2f}% / {lpr['lpr5y']:.2f}%"
    y2_txt = f"，2年期国债收益率为 {y2_cur:.2f}%（10Y-2Y 期限利差 {spread_bp:+.1f}bp）" if y2_cur is not None else ""

    commentary = (
        f"截至 {latest_date or '最新交易日'}，中债 10 年期国债收益率为 {y10_cur:.2f}%，"
        f"较近一年期初（{y10_prev_1y:.2f}%）变动 {chg_bp:+.1f}bp{y2_txt}{lpr_txt}。"
        f"当前{stance_desc}。"
        f"从历史经验看，政策与流动性拐点通常领先于市场基本面，但往往经历“表态定调—流动性投放—实体信用与预期修复”的渐进传导过程，"
        f"政策底与市场底之间常伴随情绪惯性，仍需结合后续宏观会议与财政落地节奏客观跟踪。"
    )

    return {
        "id": "policy",
        "order": 2,
        "title": "二、政策周期",
        "subtitle": "中国国债收益率（中债 10年期 / 2年期）日度走势与流动性环境",
        "radarLabel": "政策周期",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "10Y 国债收益率", "value": f"{y10_cur:.2f}%"},
            {"label": "近一年变动", "value": f"{chg_bp:+.1f}bp"},
            {"label": "2Y 国债收益率", "value": f"{y2_cur:.2f}%" if y2_cur is not None else "--"},
            {"label": "1Y / 5Y LPR", "value": f"{lpr['lpr1y']:.2f}% / {lpr['lpr5y']:.2f}%" if lpr.get("lpr1y") else "--"},
        ],
        "source": "中债估值中心（国债到期收益率曲线）· 中国人民银行（LPR）",
        "commentary": commentary,
        "chartType": "bondYield",
        "chartData": {
            "dates": dates,
            "y10": y10_vals,
            "y2": y2_vals,
            "latestDate": latest_date,
            "latestY10": round(y10_cur, 2),
            "latestY2": round(y2_cur, 2) if y2_cur is not None else None,
        },
    }


def _build_economy_dim(macro: dict[str, Any], s_985: list[dict[str, Any]]) -> dict[str, Any]:
    pmi_rows = macro.get("pmi") or []
    cpi_ppi_rows = macro.get("cpiPpi") or []

    # Build monthly closing map for 000985 (last trading day of each YYYY-MM)
    idx_month_map: dict[str, float] = {}
    for r in s_985:
        ym = str(r["date"])[:7]
        idx_month_map[ym] = float(r["close"])

    ppi_map = {r["date"]: float(r["ppi"]) for r in cpi_ppi_rows}
    cpi_map = {r["date"]: float(r["cpi"]) for r in cpi_ppi_rows}

    aligned_dates: list[str] = []
    idx_vals: list[float | None] = []
    pmi_vals: list[float] = []
    non_mfg_vals: list[float] = []
    ppi_vals: list[float | None] = []
    cpi_vals: list[float | None] = []

    for r in pmi_rows[-48:]:
        ym = r["date"]
        aligned_dates.append(ym)
        idx_vals.append(round(idx_month_map[ym], 2) if ym in idx_month_map else None)
        pmi_vals.append(round(float(r["mfg"]), 2))
        non_mfg_vals.append(round(float(r["nonMfg"]), 2))
        ppi_vals.append(round(ppi_map[ym], 2) if ym in ppi_map else None)
        cpi_vals.append(round(cpi_map[ym], 2) if ym in cpi_map else None)

    latest_ym = aligned_dates[-1] if aligned_dates else ""
    pmi_cur = pmi_vals[-1] if pmi_vals else 50.0
    pmi_prev = pmi_vals[-2] if len(pmi_vals) >= 2 else pmi_cur
    pmi_3m_avg = sum(pmi_vals[-3:]) / min(3, len(pmi_vals)) if pmi_vals else 50.0
    non_mfg_cur = non_mfg_vals[-1] if non_mfg_vals else 50.0

    valid_ppi = [v for v in ppi_vals if v is not None]
    ppi_cur = valid_ppi[-1] if valid_ppi else -1.5
    ppi_prev3 = valid_ppi[-4] if len(valid_ppi) >= 4 else ppi_cur
    valid_cpi = [v for v in cpi_vals if v is not None]
    cpi_cur = valid_cpi[-1] if valid_cpi else 0.5

    # Objective cycle scoring based on NBS official PMI + PPI level & momentum
    pmi_delta_3m = pmi_cur - pmi_3m_avg
    ppi_improving = ppi_cur > ppi_prev3

    if pmi_cur >= 50.5 and ppi_cur >= 0.0:
        score = 82.0
        short_status = "扩张修复"
        signal = "偏多"
        cycle_desc = "制造业景气与工业价格同步处于扩张通道，企业盈利修复具备较好支撑"
    elif pmi_cur >= 50.0 and (ppi_cur >= -1.0 or ppi_improving):
        score = 62.0
        short_status = "温和企稳 · 弹性偏弱"
        signal = "中性"
        cycle_desc = "制造业景气重回荣枯线上方，但工业价格仍偏温和，整体呈现方向企稳而弹性有限的特征"
    elif pmi_cur >= 49.2:
        score = 48.0
        short_status = "底部磨底 · 需求偏弱"
        signal = "中性"
        if ppi_cur > 0.0:
            cycle_desc = "制造业景气仍在荣枯线附近震荡，虽工业品价格同比回升至正区间，但实体有效需求与盈利修复弹性仍待进一步确认"
        else:
            cycle_desc = "制造业景气在荣枯线附近窄幅波动，叠加 PPI 仍处负区间，反映有效需求偏弱、业绩修复节奏偏慢"
    else:
        score = 32.0
        short_status = "景气承压"
        signal = "偏空"
        cycle_desc = "制造业景气与价格指标同步偏弱，基本面仍处寻底阶段，需等待盈利与需求指标企稳回升"

    commentary = (
        f"最新国家统计局数据显示（截至 {latest_ym or '最新月度'}）：官方制造业 PMI 为 {pmi_cur:.1f}（前值 {pmi_prev:.1f}，近3个月均值 {pmi_3m_avg:.1f}），"
        f"非制造业 PMI 为 {non_mfg_cur:.1f}；PPI 同比为 {ppi_cur:+.2f}%（较3个月前 {ppi_cur - ppi_prev3:+.2f}pct），CPI 同比为 {cpi_cur:+.2f}%。"
        f"当前{cycle_desc}。"
        f"经济周期与企业盈利（ROE/净利润）决定权益资产的中长期价值中枢；在评估基本面时，边际变化方向与修复斜率同样重要，若需求回升斜率不足，估值扩张往往难以单边持续。"
    )

    return {
        "id": "economy",
        "order": 3,
        "title": "三、经济周期",
        "subtitle": "中证全指走势与国家统计局官方景气指标（制造业 PMI / PPI / CPI）",
        "radarLabel": "经济周期",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "制造业 PMI", "value": f"{pmi_cur:.1f}"},
            {"label": "非制造业 PMI", "value": f"{non_mfg_cur:.1f}"},
            {"label": "PPI 同比", "value": f"{ppi_cur:+.2f}%"},
            {"label": "CPI 同比", "value": f"{cpi_cur:+.2f}%"},
        ],
        "source": "国家统计局（制造业/非制造业 PMI、PPI、CPI）· 中证指数官网（000985）",
        "commentary": commentary,
        "chartType": "economyCycle",
        "chartData": {
            "dates": aligned_dates,
            "indexClose": idx_vals,
            "pmi": pmi_vals,
            "nonMfg": non_mfg_vals,
            "ppi": ppi_vals,
            "cpi": cpi_vals,
        },
    }


def _build_asset_compare_dim(stats_000985: dict[str, Any], latest_close: float) -> dict[str, Any]:
    erp_10y = _compute_stats_slice(stats_000985, "erp", "10Y")
    dy_10y = _compute_stats_slice(stats_000985, "dy", "10Y")
    erp_st = erp_10y["stats"]
    dy_st = dy_10y["stats"]

    erp_cur = float(erp_st["current"])
    erp_pct = float(erp_st["percentile"])
    erp_opp = float(erp_st["opportunity"])
    erp_med = float(erp_st["median"])
    erp_dgr = float(erp_st["danger"])
    ey_cur = float(erp_st.get("earningsYield", 0.0))
    bond_cur = float(erp_st.get("bondYield10Y", 1.56))

    dy_cur = float(dy_st["current"])
    dy_pct = float(dy_st["percentile"])
    dy_opp = float(dy_st["opportunity"])
    dy_med = float(dy_st["median"])
    dy_dgr = float(dy_st["danger"])
    dy_spread = round(dy_cur - bond_cur, 2)

    score = round(_clamp(0.6 * erp_pct + 0.4 * dy_pct, 10.0, 96.0), 1)
    if score >= 75.0:
        short_status = "偏向股票\n股息率占优"
        signal = "偏多"
        rel_desc = "股票资产相对无风险债券的配置性价比处于近十年较高区间"
    elif score >= 60.0:
        short_status = "温和偏向股票"
        signal = "偏多"
        rel_desc = "股票相对债券具备一定风险补偿优势"
    elif score >= 40.0:
        short_status = "股债均衡"
        signal = "中性"
        rel_desc = "股债风险收益比处于历史均衡区间，双方性价比相对接近"
    else:
        short_status = "债券相对占优"
        signal = "偏空"
        rel_desc = "股权风险溢价偏低，股票相对债券的安全边际收窄"

    opp_note = (
        "已位于机会值上方"
        if erp_cur >= erp_opp
        else ("位于中位数与机会值之间" if erp_cur >= erp_med else "低于近十年中位数")
    )
    commentary = (
        f"以近 10 年为观测窗口，中证全指风险溢价（1/PE − 10年期国债收益率）当前为 {erp_cur:.2f}%（1/PE {ey_cur:.2f}%、10Y国债 {bond_cur:.2f}%），"
        f"处于近 10 年 {erp_pct:.2f}% 分位（机会值 {erp_opp:.2f}%、中位数 {erp_med:.2f}%、危险值 {erp_dgr:.2f}%），{opp_note}；"
        f"同时股息率为 {dy_cur:.2f}%（近 10 年 {dy_pct:.2f}% 分位），较 10 年期国债收益率高出 {dy_spread:+.2f} 个百分点。"
        f"综合来看，{rel_desc}。"
        f"需客观看待的是，资产比价同样属于中长期赔率指标，无法预测短期市场拐点，其核心意义在于提示中长期绝对回撤风险相对受控，主要暴露于阶段性波动风险。"
    )

    return {
        "id": "assetCompare",
        "order": 4,
        "title": "四、资产比价",
        "subtitle": "中证全指近 10 年风险溢价（股债收益差）与股息率相对国债收益率比较",
        "radarLabel": "资产间价格比较",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "10Y 风险溢价", "value": f"{erp_cur:.2f}%"},
            {"label": "风险溢价分位", "value": f"{erp_pct:.2f}%"},
            {"label": "10Y 股息率", "value": f"{dy_cur:.2f}%"},
            {"label": "股息率−10Y国债", "value": f"{dy_spread:+.2f}pct"},
        ],
        "source": "中证指数有限公司（000985）· 中债估值中心（10年期国债收益率日度历史）",
        "commentary": commentary,
        "chartType": "assetCompareDual",
        "chartData": {
            "currentIndex": latest_close,
            "erp": {
                "metric": "erp",
                "period": "10Y",
                "stats": erp_st,
                "dates": erp_10y["dates"],
                "values": erp_10y["values"],
                "indexClose": erp_10y["indexClose"],
                "higherIsRisk": False,
            },
            "dy": {
                "metric": "dy",
                "period": "10Y",
                "stats": dy_st,
                "dates": dy_10y["dates"],
                "values": dy_10y["values"],
                "indexClose": dy_10y["indexClose"],
                "higherIsRisk": False,
            },
        },
    }


def _build_liquidity_dim(margin_rows: list[dict[str, Any]]) -> dict[str, Any]:
    recent = margin_rows[-250:] if len(margin_rows) > 250 else margin_rows
    if recent:
        cur = recent[-1]
        latest_date = cur["date"]
        rzye_yi = float(cur["rzye"])
        rzye_wan = round(rzye_yi / 10000.0, 2)
        rzjme_last = float(cur["rzjme"])
        ratio_cur = float(cur["ratio"])
        peak_rzye = max(float(r["rzye"]) for r in recent)
        dd_pct = round(((rzye_yi - peak_rzye) / peak_rzye) * 100.0, 2) if peak_rzye > 0 else 0.0
        net5 = round(sum(float(r["rzjme"]) for r in recent[-5:]), 1)
        net20 = round(sum(float(r["rzjme"]) for r in recent[-20:]), 1)
        dates = [r["date"] for r in recent]
        rzye_series = [round(float(r["rzye"]) / 10000.0, 4) for r in recent]  # 万亿元
        rzjme_series = [round(float(r["rzjme"]), 2) for r in recent]          # 亿元
    else:
        latest_date, rzye_yi, rzye_wan, rzjme_last, ratio_cur, dd_pct, net5, net20 = (
            "", 20000.0, 2.00, 0.0, 2.40, 0.0, 0.0, 0.0
        )
        peak_rzye = 20000.0
        dates, rzye_series, rzjme_series = [], [], []

    # Radar axis represents market participation/heat (low = 热情偏冷 near center, high = 交投偏热)
    if net20 <= -500.0 or dd_pct <= -12.0:
        score = 16.0
        short_status = "热情偏冷"
        signal = "偏冷（逆向观察）"
        heat_desc = "杠杆资金持续净偿还，场内交投情绪显著降温，处于相对冷清状态"
    elif net20 <= -100.0 or dd_pct <= -6.0:
        score = 32.0
        short_status = "情绪降温"
        signal = "中性"
        heat_desc = "融资余额自高位温和回落，杠杆资金风险偏好有所收敛"
    elif net20 <= 250.0:
        score = 54.0
        short_status = "平稳中性"
        signal = "中性"
        heat_desc = "两融余额与日度净买入保持相对均衡，场内杠杆情绪平稳"
    elif net20 <= 700.0:
        score = 74.0
        short_status = "交投活跃"
        signal = "偏多"
        heat_desc = "融资资金呈温和净流入态势，场内风险偏好回升"
    else:
        score = 88.0
        short_status = "杠杆偏热"
        signal = "偏热（注意拥挤）"
        heat_desc = "杠杆资金短期加速流入，场内交易拥挤度抬升，需警惕波动放大"

    commentary = (
        f"截至 {latest_date or '最新交易日'}，沪深北全市场融资余额为 {rzye_wan:.2f} 万亿元（{rzye_yi:,.0f} 亿元），"
        f"较近一年高点（{peak_rzye / 10000.0:.2f} 万亿元）变动 {dd_pct:+.2f}%，两融余额占流通市值比为 {ratio_cur:.2f}%；"
        f"最近交易日融资净买入 {rzjme_last:+.1f} 亿元，近 5 日累计 {net5:+.1f} 亿元，近 20 日累计 {net20:+.1f} 亿元。"
        f"当前{heat_desc}。"
        f"两融资金偏同步情绪指标，预测指引意义有限，但在极端位置更具逆向参考价值：场内过度冷清往往伴随筹码出清与潜在买盘积累，而杠杆过度拥挤时则需防范波动与兑现压力。"
    )

    return {
        "id": "liquidity",
        "order": 5,
        "title": "五、资金面",
        "subtitle": "沪深北交易所官方融资余额趋势与日度融资期间净买入额",
        "radarLabel": "资金面",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "最新融资余额", "value": f"{rzye_wan:.2f}万亿"},
            {"label": "距一年高点", "value": f"{dd_pct:+.2f}%"},
            {"label": "近20日净买入", "value": f"{net20:+.1f}亿"},
            {"label": "两融占流通市值", "value": f"{ratio_cur:.2f}%"},
        ],
        "source": "沪深北交易所官方两融数据（东方财富数据中心 RPTA_RZRQ_LSHJ）",
        "commentary": commentary,
        "chartType": "marginDual",
        "chartData": {
            "dates": dates,
            "rzye": rzye_series,
            "rzjme": rzjme_series,
            "latestDate": latest_date,
            "latestRzyeWan": rzye_wan,
        },
    }


def _build_technical_dim(s_985: list[dict[str, Any]]) -> dict[str, Any]:
    # Need enough history to compute MA60 cleanly, then display last 120 trading days
    window_rows = s_985[-200:] if len(s_985) > 200 else s_985
    closes = [float(r["close"]) for r in window_rows]
    ma5_all = _rolling_ma(closes, 5)
    ma10_all = _rolling_ma(closes, 10)
    ma20_all = _rolling_ma(closes, 20)
    ma60_all = _rolling_ma(closes, 60)

    display_n = min(120, len(window_rows))
    disp_rows = window_rows[-display_n:]
    dates = [r["date"] for r in disp_rows]
    ohlc = [[float(r["open"]), float(r["close"]), float(r["low"]), float(r["high"])] for r in disp_rows]
    vals = [round(float(r.get("val") or 0.0), 1) for r in disp_rows]
    ma5 = ma5_all[-display_n:]
    ma10 = ma10_all[-display_n:]
    ma20 = ma20_all[-display_n:]
    ma60 = ma60_all[-display_n:]

    cur_close = closes[-1]
    cur_date = window_rows[-1]["date"]
    v_ma5 = ma5[-1] or cur_close
    v_ma10 = ma10[-1] or cur_close
    v_ma20 = ma20[-1] or cur_close
    v_ma60 = ma60[-1] or cur_close
    prev_ma10 = ma10[-6] if len(ma10) >= 6 and ma10[-6] is not None else v_ma10

    above_cnt = sum(1 for m in (v_ma5, v_ma10, v_ma20, v_ma60) if cur_close >= m)
    dist_ma10 = round(((cur_close - v_ma10) / v_ma10) * 100.0, 2) if v_ma10 else 0.0
    dist_ma60 = round(((cur_close - v_ma60) / v_ma60) * 100.0, 2) if v_ma60 else 0.0
    bullish_stack = v_ma5 > v_ma10 > v_ma20
    bearish_stack = v_ma5 < v_ma10 < v_ma20

    if above_cnt == 0 and bearish_stack:
        score = 10.0
        short_status = "长短期均线破位"
        signal = "偏空"
        tech_desc = "指数收盘位于 MA5/MA10/MA20/MA60 全均线下方且短期均线空头排列，空头动量占优"
    elif above_cnt <= 1:
        score = 26.0
        short_status = "短期均线压制"
        signal = "偏空"
        tech_desc = "指数受制于主要短期均线压制，下行惯性尚未完全扭转"
    elif above_cnt == 2:
        score = 50.0
        short_status = "均线震荡整固"
        signal = "中性"
        tech_desc = "指数运行于长短期均线交错区间，多空动量处于拉锯整固状态"
    elif above_cnt == 3:
        score = 72.0
        short_status = "趋势温和修复"
        signal = "偏多"
        tech_desc = "指数已收复多数关键均线，短期右侧动量呈现温和修复迹象"
    else:
        score = 88.0 if bullish_stack else 78.0
        short_status = "多头趋势占优" if bullish_stack else "站稳主要均线"
        signal = "偏多"
        tech_desc = "指数站稳 MA5/MA10/MA20/MA60 上方，右侧动量偏多，需同步留意短线乖离率"

    ma10_slope_txt = "下行" if v_ma10 < prev_ma10 else ("上行" if v_ma10 > prev_ma10 else "走平")
    commentary = (
        f"截至 {cur_date}，中证全指（000985）收盘 {cur_close:,.2f} 点，对应 MA5={v_ma5:,.2f}、MA10={v_ma10:,.2f}（近5日斜率{ma10_slope_txt}）、"
        f"MA20={v_ma20:,.2f}、MA60={v_ma60:,.2f}；当前点位偏离 10 日线 {dist_ma10:+.2f}%、偏离 60 日线 {dist_ma60:+.2f}%。"
        f"整体而言，{tech_desc}。"
        f"技术面属于典型的右侧动量指标，主要反映短期市场情绪与趋势惯性，适合辅助把握节奏而非替代基本面与估值判断。"
    )

    return {
        "id": "technical",
        "order": 6,
        "title": "六、技术面",
        "subtitle": "中证全指（000985.CSI）近 120 个交易日 K 线与 MA5 / MA10 / MA20 / MA60 动量趋势",
        "radarLabel": "技术趋势",
        "shortStatus": short_status,
        "signal": signal,
        "score": score,
        "metrics": [
            {"label": "最新收盘", "value": f"{cur_close:,.2f}"},
            {"label": "MA10 / 偏离", "value": f"{v_ma10:,.1f} ({dist_ma10:+.1f}%)"},
            {"label": "MA20 / MA60", "value": f"{v_ma20:,.1f} / {v_ma60:,.1f}"},
            {"label": "站上均线数", "value": f"{above_cnt} / 4"},
        ],
        "source": "中证指数有限公司官网（000985 日度 OHLCV 官方行情）",
        "commentary": commentary,
        "chartType": "technicalMa",
        "chartData": {
            "dates": dates,
            "ohlc": ohlc,
            "values": vals,
            "ma5": ma5,
            "ma10": ma10,
            "ma20": ma20,
            "ma60": ma60,
        },
    }


def _build_conclusion(dims: list[dict[str, Any]], latest_date: str) -> dict[str, Any]:
    by_id = {d["id"]: d for d in dims}
    val = by_id["valuation"]
    pol = by_id["policy"]
    eco = by_id["economy"]
    cmp_ = by_id["assetCompare"]
    liq = by_id["liquidity"]
    tech = by_id["technical"]

    supportive = [d["radarLabel"] for d in (val, pol, eco, cmp_, tech) if d["score"] >= 62.0]
    neutral = [d["radarLabel"] for d in (val, pol, eco, cmp_, tech) if 40.0 <= d["score"] < 62.0]
    weak = [d["radarLabel"] for d in (val, pol, eco, cmp_, tech) if d["score"] < 40.0]

    # Long-term fundamental/odds score vs short-term momentum score
    long_term_avg = round((val["score"] + pol["score"] + eco["score"] + cmp_["score"]) / 4.0, 1)
    short_term_score = tech["score"]

    if long_term_avg >= 68.0 and short_term_score < 45.0:
        stance = "中长期赔率占优 · 短期右侧仍待企稳"
        stance_tone = "balanced-positive"
        summary_lead = (
            f"截至 {latest_date}，六维模型呈现“中长期赔率偏有利、短期动量仍偏谨慎”的结构分化。"
        )
    elif long_term_avg >= 68.0 and short_term_score >= 60.0:
        stance = "基本面赔率与右侧趋势共振偏多"
        stance_tone = "positive"
        summary_lead = (
            f"截至 {latest_date}，六维模型在中长期赔率与短期技术趋势上形成相对一致的积极信号。"
        )
    elif long_term_avg <= 42.0 and short_term_score >= 65.0:
        stance = "短期趋势偏强 · 中长期赔率收敛"
        stance_tone = "cautious"
        summary_lead = (
            f"截至 {latest_date}，六维模型显示右侧动量活跃但估值与股债性价比有所收敛，需保持仓位纪律。"
        )
    elif long_term_avg <= 42.0 and short_term_score < 45.0:
        stance = "多维指标偏谨慎 · 以防守控制回撤为主"
        stance_tone = "defensive"
        summary_lead = (
            f"截至 {latest_date}，六维模型多数维度偏谨慎，中长期赔率与短期动量均尚未形成明显优势。"
        )
    else:
        stance = "多空因子交织 · 均衡配置为主"
        stance_tone = "neutral"
        summary_lead = (
            f"截至 {latest_date}，六维模型整体处于多空力量交织的均衡区间，缺乏单边极值信号。"
        )

    parts = [summary_lead]
    if supportive:
        parts.append(f"偏积极支撑维度为{'、'.join(supportive)}；")
    if neutral:
        parts.append(f"处于中性观察区间的维度为{'、'.join(neutral)}；")
    if weak:
        parts.append(f"短期承压维度为{'、'.join(weak)}；")
    parts.append(
        f"资金面表现为「{liq['shortStatus']}」（需结合逆向情绪与交易拥挤度审慎解读）。"
    )
    parts.append(
        "综合而言，市场分析本质上是概率评估而非单指标非黑即白的择时判断。"
        "建议依据六维信号的动态演变循序调整风险敞口，在赔率有利时保持耐心、在右侧承压或情绪过热时留有余地，以严格的仓位管理防范尾部风险。"
    )

    # Exact hexagon vertex order matching the reference diagram (counter-clockwise starting top-left):
    # Top-Left: 估值, Left: 政策周期, Bottom-Left: 经济周期,
    # Bottom-Right: 资产间价格比较, Right: 资金面, Top-Right: 技术趋势
    radar_order = ["valuation", "policy", "economy", "assetCompare", "liquidity", "technical"]
    radar_axes = [
        {
            "id": by_id[k]["id"],
            "name": by_id[k]["radarLabel"],
            "status": by_id[k]["shortStatus"],
            "signal": by_id[k]["signal"],
            "score": by_id[k]["score"],
            "max": 100,
        }
        for k in radar_order
    ]

    return {
        "title": "六维综合结论",
        "subtitle": f"基于官方实时数据动态计算 · 更新至 {latest_date}",
        "stance": stance,
        "stanceTone": stance_tone,
        "longTermScore": long_term_avg,
        "shortTermScore": short_term_score,
        "radarAxes": radar_axes,
        "commentary": "".join(parts),
    }


def get_six_dimensions_summary(
    csi_cache_path: Path,
    live_market: LiveMarketService,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Lightweight sidebar summary item for「六个维度分析市场」."""
    bundle = load_csindex_bundle(csi_cache_path, allow_network=allow_network, force_refresh=False)
    s_985 = bundle["series"]["000985"]
    last = s_985[-1]
    return {
        "id": "six-dimensions-market",
        "code": "MARKET.6D",
        "name": "六个维度分析市场",
        "meta": f"六维动态模型 · 截至 {last['date']}",
        "value": f"{last['close']:,.2f}",
        "changePct": round(float(last.get("changePct") or 0.0), 2),
    }


def build_six_dimensions_detail(
    csi_cache_path: Path,
    live_market: LiveMarketService,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Build complete live Six-Dimension Market Analysis workspace payload."""
    live_market.ensure_core_loaded()
    macro = live_market.get_macro_data()
    margin_rows = live_market.get_margin_series()
    bond_rows = macro.get("bondYield") or []
    bond_10y = float(bond_rows[-1]["y10"]) if bond_rows and bond_rows[-1].get("y10") is not None else 1.56

    bundle = load_csindex_bundle(csi_cache_path, allow_network=allow_network, force_refresh=False)
    s_985 = bundle["series"]["000985"]
    last_985 = s_985[-1]
    latest_date = str(last_985["date"])
    latest_close = float(last_985["close"])
    latest_chg = round(float(last_985.get("changePct") or 0.0), 2)

    csi_detail = build_csi_index_detail(
        csi_cache_path,
        index_code="000985",
        range_key="ALL",
        freq="week",
        allow_network=allow_network,
        bond_yield_10y=bond_10y,
    )
    stats_000985 = csi_detail["statsAnalysis"]

    dims = [
        _build_valuation_dim(stats_000985, latest_close),
        _build_policy_dim(macro),
        _build_economy_dim(macro, s_985),
        _build_asset_compare_dim(stats_000985, latest_close),
        _build_liquidity_dim(margin_rows),
        _build_technical_dim(s_985),
    ]
    conclusion = _build_conclusion(dims, latest_date)

    return {
        "domain": "macro",
        "domainLabel": "宏观",
        "category": "indices",
        "categoryLabel": "指数走势",
        "id": "six-dimensions-market",
        "code": "MARKET.6D",
        "title": "六个维度分析市场",
        "name": "六个维度分析市场",
        "subtitle": (
            f"官方数据实时驱动 · 中证全指 {latest_close:,.2f} ({_fmt_signed(latest_chg, 2, '%')}) · "
            f"涵盖估值、政策、经济、资产比价、资金面与技术面"
        ),
        "latestDate": latest_date,
        "updatedAt": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
        "range": "ALL",
        "supportsRange": False,
        "isSixDimensions": True,
        "dataSource": "中证指数有限公司 · 中债估值中心 · 国家统计局 · 沪深北交易所官方两融",
        "dataSourceNote": f"官方实时数据（中证指数 · 中债 · 国家统计局 · 交易所两融）· 截至 {latest_date}",
        "kpis": [
            {"label": "综合定位", "value": conclusion["stance"], "tone": "accent"},
            {"label": "中证全指", "value": f"{latest_close:,.2f}", "tone": "up" if latest_chg >= 0 else "down"},
            {"label": "PE-TTM / 分位", "value": f"{dims[0]['metrics'][0]['value']} · {dims[0]['metrics'][1]['value']}", "tone": "neutral"},
            {"label": "10Y 风险溢价", "value": f"{dims[3]['metrics'][0]['value']} ({dims[3]['metrics'][1]['value']})", "tone": "neutral"},
        ],
        "conclusion": conclusion,
        "dimensions": dims,
    }
