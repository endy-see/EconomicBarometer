"""Local JSON persistence for user's stock and fund holdings ("我的")."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_PORTFOLIO: dict[str, list[dict[str, Any]]] = {
    "stocks": [
        {
            "id": "stk-00700",
            "code": "00700.HK",
            "name": "腾讯控股",
            "sector": "互联网科技",
            "shares": 200,
            "costPrice": 397.1,
            "currentPrice": 341.4,
            "dailyChangePct": -0.12,
            "pe": 18.6,
            "dividendYield": 1.05,
            "notes": "港股核心配置，关注视频号广告与回购节奏",
            "trades": [
                {
                    "date": "2026-10-08",
                    "price": 417.2,
                    "shares": 100,
                    "side": "buy",
                    "broker": "东方财富",
                },
                {
                    "date": "2026-11-17",
                    "price": 377.0,
                    "shares": 100,
                    "side": "buy",
                    "broker": "东方财富",
                },
            ],
        },
        {
            "id": "stk-588080",
            "code": "588080.SH",
            "name": "科创50ETF易方达",
            "sector": "硬科技宽基ETF",
            "shares": 10000,
            "costPrice": 1.33,
            "currentPrice": 1.33,
            "dailyChangePct": 0.0,
            "pe": 42.0,
            "dividendYield": 0.6,
            "notes": "跟踪上证科创板50成份指数，覆盖半导体、新能源与生物医药等硬科技龙头（可点击右上角「编辑持仓」填写您的实际份额与成本）",
            "trades": [],
        },
        {
            "id": "stk-513180",
            "code": "513180.SH",
            "name": "恒生科技ETF华夏",
            "sector": "港股科技ETF",
            "shares": 10000,
            "costPrice": 0.433,
            "currentPrice": 0.433,
            "dailyChangePct": 0.0,
            "pe": 20.5,
            "dividendYield": 1.1,
            "notes": "跟踪恒生科技指数，一键布局港股互联网、新能源车与消费电子龙头（支持T+0，可点击右上角「编辑持仓」填写实际持仓）",
            "trades": [],
        },
        {
            "id": "stk-513050",
            "code": "513050.SH",
            "name": "中概互联网ETF易方达",
            "sector": "中概互联ETF",
            "shares": 10000,
            "costPrice": 0.862,
            "currentPrice": 0.862,
            "dailyChangePct": 0.0,
            "pe": 17.8,
            "dividendYield": 1.2,
            "notes": "跟踪中国互联网50指数，重仓腾讯、阿里、美团、拼多多等头部互联网平台（支持T+0，可点击右上角「编辑持仓」填写实际持仓）",
            "trades": [],
        },
        {
            "id": "stk-601939",
            "code": "601939.SH",
            "name": "建设银行",
            "sector": "国有大行·高股息",
            "shares": 1000,
            "costPrice": 12.19,
            "currentPrice": 12.19,
            "dailyChangePct": 0.0,
            "pe": 6.2,
            "dividendYield": 4.8,
            "notes": "国有四大行核心高股息防守底仓，关注净息差企稳与分红率（可点击右上角「编辑持仓」填写您的实际股数与成本）",
            "trades": [],
        },
        {
            "id": "stk-600919",
            "code": "600919.SH",
            "name": "江苏银行",
            "sector": "优质城商行·高股息",
            "shares": 1000,
            "costPrice": 13.77,
            "currentPrice": 13.77,
            "dailyChangePct": 0.0,
            "pe": 5.8,
            "dividendYield": 5.1,
            "notes": "长三角头部城商行，兼具高股息与成长韧性，关注信贷增速与不良率（可点击右上角「编辑持仓」填写您的实际股数与成本）",
            "trades": [],
        },
    ],
    "funds": [
        {
            "id": "fnd-000051",
            "code": "000051",
            "name": "华夏沪深300ETF联接A",
            "category": "宽基指数",
            "shares": 32000,
            "costNav": 1.385,
            "currentNav": 1.512,
            "dailyChangePct": 0.68,
            "feeRate": 0.15,
            "notes": "A股核心宽基定投底仓",
        },
        {
            "id": "fnd-005827",
            "code": "005827",
            "name": "易方达蓝筹精选混合",
            "category": "主动权益",
            "shares": 18000,
            "costNav": 1.920,
            "currentNav": 1.846,
            "dailyChangePct": -0.42,
            "feeRate": 1.20,
            "notes": "A+H 蓝筹均衡配置，观察消费与互联网修复",
        },
        {
            "id": "fnd-040046",
            "code": "040046",
            "name": "华安纳斯达克100ETF联接",
            "category": "跨境QDII",
            "shares": 12000,
            "costNav": 4.420,
            "currentNav": 5.185,
            "dailyChangePct": 0.94,
            "feeRate": 0.50,
            "notes": "海外科技分散配置，注意汇率与溢价风险",
        },
        {
            "id": "fnd-512890",
            "code": "512890",
            "name": "华泰柏瑞红利低波ETF",
            "category": "红利策略",
            "shares": 45000,
            "costNav": 1.045,
            "currentNav": 1.138,
            "dailyChangePct": 0.35,
            "feeRate": 0.15,
            "notes": "防守型高股息资产，平滑组合回撤",
        },
    ],
}


def _slug_id(prefix: str, code: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", code.strip()).strip("-").lower()
    return f"{prefix}-{cleaned or 'item'}"


class PortfolioStore:
    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path

    def load(self) -> dict[str, list[dict[str, Any]]]:
        if not self.file_path.is_file():
            self.save(DEFAULT_PORTFOLIO)
            return json.loads(json.dumps(DEFAULT_PORTFOLIO))
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
            stocks = raw.get("stocks") if isinstance(raw.get("stocks"), list) else []
            funds = raw.get("funds") if isinstance(raw.get("funds"), list) else []
            return {"stocks": stocks, "funds": funds}
        except (OSError, ValueError):
            return json.loads(json.dumps(DEFAULT_PORTFOLIO))

    def save(self, data: dict[str, list[dict[str, Any]]]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.file_path)

    def upsert(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        if kind not in ("stocks", "funds"):
            raise ValueError("持仓类型仅支持 stocks 或 funds。")
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise ValueError("请填写有效的代码和名称。")
        try:
            shares = float(payload.get("shares", 0))
            cost = float(payload.get("cost", payload.get("costPrice", payload.get("costNav", 0))))
            current = float(payload.get("current", payload.get("currentPrice", payload.get("currentNav", cost))))
            daily_pct = float(payload.get("dailyChangePct", 0.0))
        except (TypeError, ValueError) as exc:
            raise ValueError("份额/股数、成本价和现价必须为有效数字。") from exc
        if shares <= 0 or cost <= 0 or current <= 0:
            raise ValueError("份额/股数、成本价和现价必须大于 0。")

        data = self.load()
        prefix = "stk" if kind == "stocks" else "fnd"
        item_id = str(payload.get("id") or "").strip() or _slug_id(prefix, code)
        notes = str(payload.get("notes") or "").strip()[:300]

        if kind == "stocks":
            record = {
                "id": item_id,
                "code": code[:24],
                "name": name[:40],
                "sector": str(payload.get("sector") or "自选行业").strip()[:24],
                "shares": shares,
                "costPrice": round(cost, 4),
                "currentPrice": round(current, 4),
                "dailyChangePct": round(daily_pct, 2),
                "pe": round(float(payload.get("pe") or 18.0), 2),
                "dividendYield": round(float(payload.get("dividendYield") or 1.5), 2),
                "notes": notes,
            }
        else:
            record = {
                "id": item_id,
                "code": code[:24],
                "name": name[:40],
                "category": str(payload.get("category") or "混合型").strip()[:24],
                "shares": shares,
                "costNav": round(cost, 4),
                "currentNav": round(current, 4),
                "dailyChangePct": round(daily_pct, 2),
                "feeRate": round(float(payload.get("feeRate") or 0.5), 2),
                "notes": notes,
            }

        items = data[kind]
        for idx, existing in enumerate(items):
            if existing.get("id") == item_id:
                if "trades" in payload and isinstance(payload["trades"], list):
                    record["trades"] = payload["trades"]
                elif existing.get("trades"):
                    record["trades"] = existing["trades"]
                items[idx] = record
                break
        else:
            if "trades" in payload and isinstance(payload["trades"], list):
                record["trades"] = payload["trades"]
            items.append(record)

        self.save(data)
        return record

    def delete(self, kind: str, item_id: str) -> bool:
        if kind not in ("stocks", "funds"):
            raise ValueError("持仓类型仅支持 stocks 或 funds。")
        data = self.load()
        before = len(data[kind])
        data[kind] = [item for item in data[kind] if item.get("id") != item_id]
        if len(data[kind]) == before:
            return False
        self.save(data)
        return True
