"""Local HTTP server for Finance Fabric.

Serves whitelisted static files and JSON APIs on 127.0.0.1:4174 (configurable via PORT).
Reuses LLM_API_URL / LLM_API_KEY / LLM_AUTH_MODE / LLM_MODEL from local .env or
../Hackathon-KnowledgeFabric/.env without exposing secrets to the browser.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib import parse as urllib_parse

from data_provider import FinanceDataProvider
from llm_client import (
    LlmAnalysisCache,
    LlmConfig,
    LlmError,
    analyze_item,
    chat_about_item,
    load_llm_config,
    parse_dotenv_file,
)
from portfolio_store import PortfolioStore

WORKSPACE = Path(__file__).resolve().parent
BODY_LIMIT = 100 * 1024

STATIC_FILES = {
    "index.html",
    "styles.css",
    "app.js",
    "charts.js",
    "ai-panel.js",
    "vendor/echarts.min.js",
    "vendor/markdown-it.umd.min.js",
    "vendor/purify.min.js",
}

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


class HttpError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _validate_authority(headers: Any, port: int) -> None:
    host = headers.get("Host") or ""
    allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if port == 80:
        allowed.update({"127.0.0.1", "localhost"})
    if host not in allowed:
        raise HttpError(403, "请求的 Host 不被允许，请通过本机服务地址访问。")
    origin = headers.get("Origin")
    if origin is not None and origin != f"http://{host}":
        raise HttpError(403, "不允许跨来源请求。")
    if headers.get("Sec-Fetch-Site") == "cross-site":
        raise HttpError(403, "不允许跨站点请求。")


def create_server(
    root: Path = WORKSPACE,
    port: int = 4174,
    llm_config: LlmConfig | None = None,
    portfolio_path: Path | None = None,
    llm_cache_path: Path | None = None,
    llm_analyzer=analyze_item,
    llm_chatter=chat_about_item,
    allow_network: bool = True,
) -> ThreadingHTTPServer:
    config = llm_config or load_llm_config(root)
    store = PortfolioStore(portfolio_path or (root / "data" / "portfolio.json"))
    llm_cache = LlmAnalysisCache(llm_cache_path or (root / "data" / "llm_analysis_cache.json"))
    provider = FinanceDataProvider(store, allow_network=allow_network)
    if allow_network and config.configured:
        threading.Thread(
            target=provider.func_med.start_background_translations,
            args=(config,),
            name="func-med-startup-translate",
            daemon=True,
        ).start()

    class FinanceHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal logs concise and free of sensitive payload data.
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            ctype = (self.headers.get("Content-Type") or "").lower()
            if not ctype.startswith("application/json"):
                raise HttpError(415, "请使用 application/json 提交请求。")
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError as exc:
                raise HttpError(400, "无效的 Content-Length。") from exc
            if length <= 0 or length > BODY_LIMIT:
                raise HttpError(413 if length > BODY_LIMIT else 400, "请求体为空或超过 100KB 限制。")
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as exc:
                raise HttpError(400, "请求正文必须是有效的 UTF-8 JSON。") from exc
            if not isinstance(parsed, dict):
                raise HttpError(400, "请求正文必须是 JSON 对象。")
            return parsed

        def _serve_static(self, pathname: str) -> None:
            rel = "index.html" if pathname == "/" else pathname.lstrip("/")
            if rel not in STATIC_FILES:
                raise HttpError(404, "资源不存在或不允许访问。")
            file_path = (root / rel).resolve()
            if not str(file_path).startswith(str(root.resolve())) or not file_path.is_file():
                raise HttpError(404, "文件不存在。")
            data = file_path.read_bytes()
            mime = MIME_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _dispatch(self) -> None:
            actual_port = self.server.server_address[1]
            _validate_authority(self.headers, actual_port)
            parsed = urllib_parse.urlsplit(self.path)
            pathname = parsed.path
            query = urllib_parse.parse_qs(parsed.query)

            if self.command in ("GET", "HEAD"):
                if pathname == "/api/ai/cached":
                    domain = (query.get("domain") or [""])[0]
                    category = (query.get("category") or [""])[0]
                    item_id = (query.get("id") or [""])[0]
                    cached = llm_cache.get(domain, category, item_id)
                    if cached:
                        return self._send_json(
                            200,
                            {
                                "cached": True,
                                "analysis": cached["analysis"],
                                "model": cached.get("model") or "",
                                "updatedAt": cached.get("updatedAt") or "",
                            },
                        )
                    return self._send_json(200, {"cached": False})
                if pathname == "/api/health":
                    return self._send_json(
                        200,
                        {
                            "ok": True,
                            "configured": config.configured,
                            "model": config.model or None,
                            "configSource": config.source,
                        },
                    )
                if pathname == "/api/catalog":
                    return self._send_json(200, provider.get_catalog())
                if pathname == "/api/papers/translate-status":
                    return self._send_json(200, provider.func_med.get_background_translation_status())
                if pathname == "/api/papers/video/status":
                    item_id = (query.get("id") or [""])[0].strip()
                    if not item_id:
                        raise HttpError(400, "缺少论文 ID。")
                    return self._send_json(200, provider.func_med.media.get_video_status(item_id))
                if pathname == "/api/papers/video/file":
                    item_id = (query.get("id") or [""])[0].strip().upper()
                    if not item_id or not item_id.startswith("PMC") or not item_id[3:].isdigit():
                        raise HttpError(400, "无效的论文 ID。")
                    mp4_path = provider.func_med.papers_dir / f"{item_id}.mp4"
                    if not mp4_path.is_file():
                        raise HttpError(404, "该论文尚未导出科普视频。")
                    download = (query.get("download") or ["0"])[0] == "1"
                    file_size = mp4_path.stat().st_size
                    range_hdr = self.headers.get("Range")
                    start = 0
                    end = file_size - 1
                    status_code = 200
                    if range_hdr and range_hdr.startswith("bytes="):
                        spec = range_hdr[6:].split(",")[0].strip()
                        parts = spec.split("-")
                        try:
                            if parts[0]:
                                start = max(0, int(parts[0]))
                            if len(parts) > 1 and parts[1]:
                                end = min(file_size - 1, int(parts[1]))
                            if start <= end < file_size:
                                status_code = 206
                            else:
                                start, end = 0, file_size - 1
                        except ValueError:
                            start, end = 0, file_size - 1
                    chunk_len = end - start + 1
                    self.send_response(status_code)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(chunk_len))
                    if status_code == 206:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                    if download:
                        self.send_header("Content-Disposition", f'attachment; filename="{item_id}_functional_medicine.mp4"')
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    if self.command != "HEAD":
                        try:
                            with mp4_path.open("rb") as f:
                                f.seek(start)
                                remaining = chunk_len
                                while remaining > 0:
                                    buf = f.read(min(65536, remaining))
                                    if not buf:
                                        break
                                    self.wfile.write(buf)
                                    remaining -= len(buf)
                        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                            pass
                    return
                if pathname == "/api/detail":
                    domain = (query.get("domain") or [""])[0]
                    category = (query.get("category") or [""])[0]
                    item_id = (query.get("id") or [""])[0]
                    range_key = (query.get("range") or ["3M"])[0]
                    freq = (query.get("freq") or ["week"])[0]
                    raw_year = (query.get("year") or [""])[0]
                    raw_month = (query.get("month") or [""])[0]
                    year_val = int(raw_year) if raw_year.isdigit() else None
                    month_val = int(raw_month) if raw_month.isdigit() else None
                    try:
                        detail = provider.get_detail(
                            domain, category, item_id, range_key, freq=freq, year=year_val, month=month_val
                        )
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    return self._send_json(200, detail)
                if pathname == "/api/portfolio":
                    return self._send_json(200, store.load())
                return self._serve_static(pathname)

            if self.command == "POST":
                body = self._read_json()
                if pathname == "/api/refresh":
                    refreshed = provider.refresh_all()
                    if allow_network and config.configured:
                        provider.func_med.start_background_translations(config)
                    return self._send_json(200, refreshed)

                if pathname == "/api/portfolio":
                    kind = str(body.get("kind") or "")
                    try:
                        saved = store.upsert(kind, body)
                    except ValueError as exc:
                        raise HttpError(400, str(exc)) from exc
                    return self._send_json(200, {"saved": saved, "portfolio": store.load()})

                if pathname == "/api/papers/translate":
                    item_id = str(body.get("id") or "").strip()
                    force = bool(body.get("force", False))
                    if not item_id:
                        raise HttpError(400, "缺少论文 ID。")
                    try:
                        result = provider.func_med.translate_and_interpret(item_id, config, force=force)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    return self._send_json(200, result)

                if pathname == "/api/papers/translate-missing":
                    return self._send_json(200, provider.func_med.start_background_translations(config))

                if pathname == "/api/papers/delete":
                    item_id = str(body.get("id") or "").strip()
                    if not item_id:
                        raise HttpError(400, "缺少论文 ID。")
                    try:
                        result = provider.func_med.delete_and_replenish_paper(item_id, llm_config=config)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    return self._send_json(200, result)

                if pathname == "/api/papers/media-copy":
                    item_id = str(body.get("id") or "").strip()
                    force = bool(body.get("force", False))
                    if not item_id:
                        raise HttpError(400, "缺少论文 ID。")
                    try:
                        detail = provider.func_med.get_paper_detail(item_id)
                        result = provider.func_med.media.generate_media_copy(detail, config, force=force)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    except RuntimeError as exc:
                        raise HttpError(500, str(exc)) from exc
                    return self._send_json(200, result)

                if pathname == "/api/papers/video/generate":
                    item_id = str(body.get("id") or "").strip()
                    force = bool(body.get("force", False))
                    voice = str(body.get("voice") or "zh-CN-XiaoxiaoNeural").strip()
                    if not item_id:
                        raise HttpError(400, "缺少论文 ID。")
                    try:
                        detail = provider.func_med.get_paper_detail(item_id)
                        status = provider.func_med.media.start_video_export(detail, config, force=force, voice=voice)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    return self._send_json(200, status)

                if pathname == "/api/ebooks/bookmark":
                    book_id = str(body.get("bookId") or "").strip()
                    if not book_id:
                        raise HttpError(400, "缺少电子书 ID。")
                    bm_raw = body.get("bookmark")
                    if bm_raw is not None and not isinstance(bm_raw, dict):
                        raise HttpError(400, "书签格式无效。")
                    saved = provider.my_ebooks.save_bookmark(book_id, bm_raw)
                    return self._send_json(200, {"bookId": book_id, "bookmark": saved})

                if pathname == "/api/ebooks/notes":
                    book_id = str(body.get("bookId") or "").strip()
                    note_raw = body.get("note")
                    if not book_id or not isinstance(note_raw, dict):
                        raise HttpError(400, "缺少电子书 ID 或笔记内容。")
                    try:
                        saved_note = provider.my_ebooks.add_note(book_id, note_raw)
                    except ValueError as exc:
                        raise HttpError(400, str(exc)) from exc
                    return self._send_json(
                        200,
                        {"bookId": book_id, "note": saved_note, "notes": provider.my_ebooks.get_notes(book_id)},
                    )

                if pathname == "/api/ai/analyze":
                    domain = str(body.get("domain") or "")
                    category = str(body.get("category") or "")
                    item_id = str(body.get("id") or "")
                    range_key = str(body.get("range") or "3M")
                    try:
                        detail = provider.get_detail(domain, category, item_id, range_key)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    try:
                        result = llm_analyzer(detail, config)
                        rec = llm_cache.set(domain, category, item_id, result["content"], result["model"])
                        return self._send_json(
                            200,
                            {
                                "analysis": result["content"],
                                "model": result["model"],
                                "updatedAt": rec["updatedAt"],
                                "fromCache": False,
                            },
                        )
                    except LlmError:
                        cached = llm_cache.get(domain, category, item_id)
                        if cached:
                            return self._send_json(
                                200,
                                {
                                    "analysis": cached["analysis"],
                                    "model": cached.get("model") or "cached",
                                    "updatedAt": cached.get("updatedAt") or "",
                                    "fromCache": True,
                                    "fallbackNotice": "当前大模型不可用，已自动加载历史最新缓存解读。",
                                },
                            )
                        raise

                if pathname == "/api/ai/chat":
                    domain = str(body.get("domain") or "")
                    category = str(body.get("category") or "")
                    item_id = str(body.get("id") or "")
                    range_key = str(body.get("range") or "3M")
                    question = str(body.get("question") or "").strip()
                    history = body.get("history") if isinstance(body.get("history"), list) else []
                    if not question:
                        raise HttpError(400, "请输入要追问的问题。")
                    try:
                        detail = provider.get_detail(domain, category, item_id, range_key)
                    except KeyError as exc:
                        raise HttpError(404, str(exc)) from exc
                    result = llm_chatter(detail, question, history, config)
                    return self._send_json(200, {"reply": result["content"], "model": result["model"]})

                raise HttpError(404, "未找到该 API 接口。")

            if self.command == "DELETE":
                if pathname == "/api/ebooks/notes":
                    book_id = (query.get("bookId") or [""])[0].strip()
                    note_id = (query.get("noteId") or [""])[0].strip()
                    if not book_id or not note_id:
                        raise HttpError(400, "缺少电子书 ID 或笔记 ID。")
                    deleted = provider.my_ebooks.delete_note(book_id, note_id)
                    if not deleted:
                        raise HttpError(404, "未找到要删除的读书笔记。")
                    return self._send_json(
                        200,
                        {"deleted": True, "notes": provider.my_ebooks.get_notes(book_id)},
                    )
                if pathname == "/api/portfolio":
                    kind = (query.get("kind") or [""])[0]
                    item_id = (query.get("id") or [""])[0]
                    try:
                        deleted = store.delete(kind, item_id)
                    except ValueError as exc:
                        raise HttpError(400, str(exc)) from exc
                    if not deleted:
                        raise HttpError(404, "未找到要删除的持仓记录。")
                    return self._send_json(200, {"deleted": True, "portfolio": store.load()})
                raise HttpError(404, "未找到该 API 接口。")

            raise HttpError(405, "不支持的请求方法。")

        def _handle_safely(self) -> None:
            try:
                self._dispatch()
            except HttpError as exc:
                self._send_json(exc.status, {"error": str(exc)})
            except LlmError as exc:
                self._send_json(exc.status, {"error": str(exc)})
            except Exception:
                self._send_json(500, {"error": "服务器内部错误，请稍后重试。"})

        def do_GET(self) -> None:
            self._handle_safely()

        def do_HEAD(self) -> None:
            self._handle_safely()

        def do_POST(self) -> None:
            self._handle_safely()

        def do_DELETE(self) -> None:
            self._handle_safely()

    return ThreadingHTTPServer(("127.0.0.1", port), FinanceHandler)


def resolve_port(root: Path = WORKSPACE) -> int:
    local_env = parse_dotenv_file(root / ".env")
    raw = (os.environ.get("PORT") or local_env.get("PORT") or "4174").strip()
    try:
        port = int(raw)
        if 1 <= port <= 65535:
            return port
    except ValueError:
        pass
    return 4174


if __name__ == "__main__":
    listen_port = resolve_port(WORKSPACE)
    cfg = load_llm_config(WORKSPACE)
    httpd = create_server(WORKSPACE, port=listen_port, llm_config=cfg)
    print(f"Finance Fabric listening on http://127.0.0.1:{listen_port}")
    print(f"LLM configured: {cfg.configured} | model: {cfg.model or 'none'} | source: {cfg.source}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Finance Fabric...")
    finally:
        httpd.server_close()
