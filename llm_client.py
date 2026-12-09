"""LLM configuration and Chat Completions client for Finance Fabric.

Automatically inherits LLM_API_URL, LLM_API_KEY, LLM_AUTH_MODE, and LLM_MODEL
from ../Hackathon-KnowledgeFabric/.env when not overridden locally.
Never logs or exposes API keys.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import threading
from typing import Any
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

DEFAULT_API_URL = "https://api.openai.com/v1/chat/completions"
LLM_ENV_KEYS = ("LLM_API_URL", "LLM_API_KEY", "LLM_AUTH_MODE", "LLM_MODEL")
UPSTREAM_LIMIT = 1024 * 1024

ANALYZE_SYSTEM_PROMPT = "\n".join([
    "你是 Finance Fabric 的中文金融研究助手，擅长宏观经济指标、行业研究与个人股票/基金持仓分析。",
    "请基于用户提供的结构化数据快照，给出清晰、客观、分点呈现的中文解读：",
    "1. 核心结论与当前状态（1-2 句话概括）；",
    "2. 关键数据与趋势解读（结合最新数值、涨跌幅、估值或盈亏表现）；",
    "3. 值得关注的风险点或后续观察指标。",
    "严格基于传入的数据与通用金融常识分析，不要编造未提供的精确财报数字或虚构新闻。",
    "如果当前为示例/模拟数据，请在分析时专注框架逻辑并客观说明。",
    "文末简短注明：以上分析仅供参考，不构成投资建议。",
])

CHAT_SYSTEM_PROMPT = "\n".join([
    "你是 Finance Fabric 的中文金融研究助手。当前用户正在查看某个宏观指标、行业板块或个人持仓标的。",
    "请结合提供的标的上下文快照和历史对话，简洁、准确地用中文回答用户的追问。",
    "不要编造未给出的实时公告或虚构数据；若信息不足请明确说明。",
    "回答仅供参考，不构成具体投资建议。",
])


@dataclass(frozen=True)
class LlmConfig:
    key: str
    model: str
    url: str | None
    auth_mode: str
    configured: bool
    source: str


class LlmError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class _NoRedirectHandler(urllib_request.HTTPRedirectHandler):
    """Never forward credentials across HTTP redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise LlmError(502, "模型接口不允许重定向，请检查 LLM_API_URL 配置。")


def parse_dotenv_file(path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE .env file without mutating os.environ."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[7:].strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def _validate_api_url(raw_url: str) -> str | None:
    try:
        parsed = urllib_parse.urlparse(raw_url)
    except ValueError:
        return None
    if not parsed.scheme or not parsed.hostname:
        return None
    if parsed.username or parsed.password or parsed.fragment:
        return None
    loopback = parsed.hostname in ("127.0.0.1", "localhost", "::1")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
        return None
    return raw_url


def load_llm_config(
    workspace_dir: Path,
    env: dict[str, str] | None = None,
    fallback_env_path: Path | None = None,
) -> LlmConfig:
    """Resolve LLM config: process env > local .env > Knowledge Fabric .env."""
    base_env = dict(os.environ) if env is None else dict(env)
    local_env = parse_dotenv_file(workspace_dir / ".env")
    if fallback_env_path is None:
        fallback_env_path = workspace_dir.parent / "Hackathon-KnowledgeFabric" / ".env"
    kf_env = parse_dotenv_file(fallback_env_path)

    merged: dict[str, str] = {}
    used_sources: set[str] = set()
    for k in LLM_ENV_KEYS:
        if (base_env.get(k) or "").strip():
            merged[k] = base_env[k].strip()
            used_sources.add("env")
        elif (local_env.get(k) or "").strip():
            merged[k] = local_env[k].strip()
            used_sources.add("local-.env")
        elif (kf_env.get(k) or "").strip():
            merged[k] = kf_env[k].strip()
            used_sources.add("KnowledgeFabric-.env")
        else:
            merged[k] = ""

    key = merged["LLM_API_KEY"]
    model = merged["LLM_MODEL"]
    auth_mode = merged["LLM_AUTH_MODE"] or "bearer"
    raw_url = merged["LLM_API_URL"] or DEFAULT_API_URL
    valid_url = _validate_api_url(raw_url)
    configured = bool(key and model and valid_url and auth_mode in ("bearer", "api-key"))
    source = ", ".join(sorted(used_sources)) if used_sources else "unconfigured"
    return LlmConfig(
        key=key,
        model=model,
        url=valid_url,
        auth_mode=auth_mode,
        configured=configured,
        source=source,
    )


def call_chat_completions(
    messages: list[dict[str, str]],
    config: LlmConfig,
    timeout_s: float = 60.0,
) -> dict[str, str]:
    if not config.configured or not config.url:
        raise LlmError(
            503,
            "尚未检测到可用的大模型配置。请确认 Knowledge Fabric 或当前目录的 .env 已设置 LLM_API_KEY、LLM_MODEL 与 LLM_API_URL。",
        )

    headers = {"Content-Type": "application/json"}
    if config.auth_mode == "api-key":
        headers["api-key"] = config.key
    else:
        headers["Authorization"] = f"Bearer {config.key}"

    payload = json.dumps(
        {
            "model": config.model,
            "stream": False,
            "messages": messages,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    req = urllib_request.Request(config.url, data=payload, headers=headers, method="POST")
    opener = urllib_request.build_opener(_NoRedirectHandler())
    try:
        with opener.open(req, timeout=timeout_s) as resp:
            raw = resp.read(UPSTREAM_LIMIT + 1)
            if len(raw) > UPSTREAM_LIMIT:
                raise LlmError(502, "模型响应体积超出限制。")
            data = json.loads(raw.decode("utf-8"))
    except LlmError:
        raise
    except TimeoutError as exc:
        raise LlmError(504, "大模型响应超时，请稍后重试。") from exc
    except urllib_error.HTTPError as exc:
        raise LlmError(502, f"大模型上游返回 HTTP {exc.code}，请检查模型配置或网络。") from exc
    except Exception as exc:
        raise LlmError(502, "大模型服务暂时不可用，请检查配置及网络后重试。") from exc

    choices = data.get("choices") or []
    content = (choices[0].get("message", {}).get("content") if choices else None) or ""
    if not isinstance(content, str) or not content.strip():
        raise LlmError(502, "大模型未返回有效文本内容。")
    return {"content": content.strip(), "model": config.model}


def build_context_snapshot(detail: dict[str, Any]) -> str:
    """Compact structured summary of the currently selected item for LLM prompts."""
    snapshot = {
        "domain": detail.get("domainLabel"),
        "category": detail.get("categoryLabel"),
        "title": detail.get("title"),
        "code": detail.get("code"),
        "subtitle": detail.get("subtitle"),
        "dataSourceNote": detail.get("dataSourceNote"),
        "range": detail.get("range"),
        "kpis": detail.get("kpis", []),
        "summary": detail.get("summary"),
        "highlights": detail.get("highlights", []),
        "tablePreview": (detail.get("table", {}).get("rows") or [])[:8],
    }
    return json.dumps(snapshot, ensure_ascii=False, indent=2)


def analyze_item(detail: dict[str, Any], config: LlmConfig, timeout_s: float = 60.0) -> dict[str, str]:
    context = build_context_snapshot(detail)
    messages = [
        {"role": "system", "content": ANALYZE_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"以下是用户当前选中的金融数据快照，请进行深度解读：\n```json\n{context}\n```",
        },
    ]
    return call_chat_completions(messages, config, timeout_s=timeout_s)


def chat_about_item(
    detail: dict[str, Any],
    question: str,
    history: list[dict[str, str]],
    config: LlmConfig,
    timeout_s: float = 60.0,
) -> dict[str, str]:
    context = build_context_snapshot(detail)
    messages: list[dict[str, str]] = [
        {"role": "system", "content": CHAT_SYSTEM_PROMPT},
        {
            "role": "system",
            "content": f"当前标的上下文快照：\n```json\n{context}\n```",
        },
    ]
    for msg in history[-8:]:
        role = msg.get("role")
        content = (msg.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:4000]})
    messages.append({"role": "user", "content": question.strip()[:4000]})
    return call_chat_completions(messages, config, timeout_s=timeout_s)


class LlmAnalysisCache:
    """Thread-safe persistent cache for LLM item analyses (`data/llm_analysis_cache.json`).

    Personal stock holdings (`mine:stocks:*`) are intentionally excluded from disk persistence
    so private position data is never committed to git.
    """

    def __init__(self, cache_path: Path) -> None:
        self.cache_path = cache_path
        self._lock = threading.Lock()

    @staticmethod
    def _make_key(domain: str, category: str, item_id: str) -> str:
        return f"{domain}:{category}:{item_id}"

    @staticmethod
    def _is_private(domain: str, category: str) -> bool:
        return domain == "mine" and category == "stocks"

    def _read_all(self) -> dict[str, dict[str, Any]]:
        if not self.cache_path.is_file():
            return {}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, domain: str, category: str, item_id: str) -> dict[str, Any] | None:
        if self._is_private(domain, category):
            return None
        with self._lock:
            entry = self._read_all().get(self._make_key(domain, category, item_id))
            return dict(entry) if isinstance(entry, dict) and entry.get("analysis") else None

    def set(self, domain: str, category: str, item_id: str, analysis: str, model: str) -> dict[str, Any]:
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M")
        record = {"analysis": analysis, "model": model, "updatedAt": now_iso}
        if self._is_private(domain, category):
            return record
        with self._lock:
            data = self._read_all()
            data[self._make_key(domain, category, item_id)] = record
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.cache_path)
        return record

