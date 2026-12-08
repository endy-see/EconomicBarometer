"""VipBooks (https://vipbooks.org/) book catalog & detail service for Finance Fabric.

Fetches the full catalog from https://vipbooks.org/api/books (4 paginated requests,
cached locally in `data/vipbooks_cache.json`) and lazily fetches + caches each book's
structured reading notes from https://vipbooks.org/books/{seq_no} (内容简介、核心要点脑图、
章节总结、相关金句、相关感悟) in `data/vipbooks_details_cache.json`.
"""

from __future__ import annotations

import html as html_lib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib import request as urllib_request

VIPBOOKS_BASE = "https://vipbooks.org"
CATALOG_TTL_SECONDS = 24 * 3600
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
CST = timezone(timedelta(hours=8))

BOOK_CATEGORY_MAP = {
    "invest": "投资类",
    "business": "商业类",
    "history": "格局和历史类",
    "other": None,  # everything not in the above three
}

BOOK_CATEGORY_LABELS = {
    "invest": "投资",
    "business": "商业",
    "history": "格局和历史",
    "other": "其他",
}

# Minimal offline fallback used only when allow_network=False and no local cache exists
FALLBACK_BOOKS: list[dict[str, Any]] = [
    {
        "seq_no": 389,
        "title": "投资中最常犯的错",
        "summary": "英国作家约阿希姆·克莱门特剖析投资心理误区，揭示我们每日习以为常却致命的认知偏差。",
        "cover_url": "/images/389_cover.webp",
        "tags": [{"name": "投资类"}],
        "authors_text": "[英] 约阿希姆·克莱门特",
        "translator_text": "",
        "publisher": "机械工业出版社",
        "book_publish_year": 2022,
        "douban_rating": 7.2,
        "douban_url": "https://book.douban.com/subject/36018992/",
        "publish_at": "2026-11-11",
        "total_audio_duration_seconds": 5698,
    },
    {
        "seq_no": 386,
        "title": "AI未来已来",
        "summary": "梳理人工智能从底层算力到商业应用演进的产业脉络与企业转型路径。",
        "cover_url": "/images/386_cover.webp",
        "tags": [{"name": "商业类"}],
        "authors_text": "产业研究精选",
        "translator_text": "",
        "publisher": "中信出版集团",
        "book_publish_year": 2025,
        "douban_rating": 7.1,
        "douban_url": "",
        "publish_at": "2026-11-01",
        "total_audio_duration_seconds": 4800,
    },
    {
        "seq_no": 390,
        "title": "道德经",
        "summary": "老子《道德经》五千言蕴含无穷智慧，结合投资、人生与创业视角领悟周期与底层逻辑。",
        "cover_url": "/images/390_cover.webp",
        "tags": [{"name": "格局和历史类"}],
        "authors_text": "老子",
        "translator_text": "张景，张松辉",
        "publisher": "中华书局",
        "book_publish_year": 2022,
        "douban_rating": 9.5,
        "douban_url": "https://book.douban.com/subject/35461183/",
        "publish_at": "2026-11-15",
        "total_audio_duration_seconds": 6120,
    },
    {
        "seq_no": 380,
        "title": "查理芒格传",
        "summary": "回顾查理·芒格的人生轨迹与多元思维模型，呈现长期主义与理性决策的典范。",
        "cover_url": "/images/380_cover.webp",
        "tags": [{"name": "传记类"}],
        "authors_text": "珍妮特·洛尔",
        "translator_text": "",
        "publisher": "中信出版社",
        "book_publish_year": 2010,
        "douban_rating": 7.4,
        "douban_url": "https://book.douban.com/subject/4119096/",
        "publish_at": "2026-10-20",
        "total_audio_duration_seconds": 5400,
    },
]


def _http_get(url: str, timeout: int = 15) -> str:
    req = urllib_request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urllib_request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _strip_tags(raw: str) -> str:
    s = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    s = html_lib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _format_duration(seconds: Any) -> str:
    try:
        sec = int(seconds or 0)
    except (TypeError, ValueError):
        return "--"
    if sec <= 0:
        return "--"
    h = sec // 3600
    m = (sec % 3600) // 60
    if h > 0:
        return f"{h}h {m}m"
    return f"{m}m"


def _parse_markdown_tree(markdown: str, root_title: str) -> dict[str, Any]:
    """Parse indented bullet markdown (markmap format) into an ECharts tree object."""
    lines = [ln for ln in (markdown or "").splitlines() if ln.strip().startswith("-")]
    if not lines:
        return {"name": root_title, "children": []}

    root: dict[str, Any] | None = None
    stack: list[tuple[int, dict[str, Any]]] = []

    for line in lines:
        indent = len(line) - len(line.lstrip(" "))
        text = line.lstrip(" ").lstrip("-").strip()
        if not text:
            continue
        node: dict[str, Any] = {"name": text, "children": []}
        if root is None:
            root = node
            stack = [(indent, node)]
            continue
        while len(stack) > 1 and stack[-1][0] >= indent:
            stack.pop()
        if stack[-1][0] >= indent:
            # Peer of root — attach under synthetic root
            if root["name"] != root_title:
                old_root = root
                root = {"name": root_title, "children": [old_root, node]}
                stack = [(-1, root), (indent, node)]
            else:
                root["children"].append(node)
                stack = [(-1, root), (indent, node)]
        else:
            stack[-1][1]["children"].append(node)
            stack.append((indent, node))

    return root or {"name": root_title, "children": []}


def _tree_to_chapters(tree: dict[str, Any], intro: str) -> list[dict[str, Any]]:
    """Convert structured mind-map branches into collapsible vertical chapter summaries."""
    chapters: list[dict[str, Any]] = []
    branches = tree.get("children") or []

    def _flatten_points(node: dict[str, Any], prefix: str = "") -> list[str]:
        pts: list[str] = []
        kids = node.get("children") or []
        if not kids:
            pts.append(f"{prefix}{node['name']}" if prefix else node["name"])
            return pts
        for k in kids:
            if k.get("children"):
                pts.extend(_flatten_points(k, f"{k['name']}："))
            else:
                pts.append(f"{prefix}{k['name']}" if prefix else k["name"])
        return pts

    for idx, br in enumerate(branches, start=1):
        title = br.get("name", f"第 {idx} 节")
        kids = br.get("children") or []
        if kids:
            points: list[str] = []
            for k in kids:
                if k.get("children"):
                    sub_items = [c["name"] for c in k["children"]]
                    points.append(f"{k['name']}：{'；'.join(sub_items)}")
                else:
                    points.append(k["name"])
        else:
            # Leaf at level-1 (e.g., "核心观点：...") — split on colon if descriptive
            points = [title]
        chapters.append({
            "index": idx,
            "title": title,
            "points": points,
        })

    if not chapters and intro:
        chapters.append({
            "index": 1,
            "title": "核心内容提要",
            "points": [s.strip() for s in re.split(r"[。；]", intro) if s.strip()][:5],
        })
    return chapters


def parse_vipbooks_detail_html(raw_html: str, book_meta: dict[str, Any]) -> dict[str, Any]:
    """Parse 内容简介, 核心要点脑图, 章节总结, 相关金句, 相关感悟 from vipbooks.org SSR HTML."""
    # 1. Extract 内容简介
    intro = ""
    m_intro = re.search(
        r"<h2[^>]*>\s*内容简介\s*</h2>\s*<p[^>]*>(.*?)</p>",
        raw_html,
        flags=re.S,
    )
    if m_intro:
        intro = _strip_tags(m_intro.group(1))
    if not intro:
        intro = str(book_meta.get("summary") or "").strip()

    # 2. Extract 核心要点脑图 markdown from Next.js __next_f RSC chunks
    mindmap_md = ""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', raw_html)
    joined_rsc = ""
    for c in chunks:
        try:
            joined_rsc += json.loads(f'"{c}"')
        except Exception:
            joined_rsc += c

    m_md = re.search(r'"markdown"\s*:\s*"((?:[^"\\]|\\.)*)"', joined_rsc)
    if m_md:
        try:
            mindmap_md = json.loads(f'"{m_md.group(1)}"')
        except Exception:
            mindmap_md = m_md.group(1).replace("\\n", "\n")

    mindmap_tree = _parse_markdown_tree(mindmap_md, str(book_meta.get("title") or "核心脑图"))

    # 3. Build collapsible vertical chapter summaries from structured mindmap hierarchy
    chapters = _tree_to_chapters(mindmap_tree, intro)

    # 4. Extract 相关金句
    quotes: list[str] = []
    m_quotes_sec = re.search(
        r"<h2[^>]*>\s*相关金句\s*</h2>(.*?)(?:<h2[^>]*>|<footer|</main>)",
        raw_html,
        flags=re.S,
    )
    if m_quotes_sec:
        for p_match in re.findall(r"<p[^>]*>(.*?)</p>", m_quotes_sec.group(1), flags=re.S):
            txt = _strip_tags(p_match).strip(' "“”\'')
            if txt and txt not in quotes:
                quotes.append(txt)

    # 5. Extract 相关感悟 (if present)
    thoughts: list[dict[str, str]] = []
    m_thoughts_sec = re.search(
        r"<h2[^>]*>\s*相关感悟\s*</h2>(.*?)(?:<h2[^>]*>|<footer|</main>)",
        raw_html,
        flags=re.S,
    )
    if m_thoughts_sec:
        sec_html = m_thoughts_sec.group(1)
        # Each thought card typically has a date (YYYY-MM-DD HH:MM) + reason + excerpt
        cards = re.split(r'(?=<div[^>]*style="padding:16px)', sec_html)
        for card in cards:
            text = _strip_tags(card)
            if not text or len(text) < 8:
                continue
            m_dt = re.search(r"(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2})?)", text)
            dt_str = m_dt.group(1) if m_dt else ""
            # Also try extracting paragraphs/spans cleanly
            ps = [_strip_tags(x) for x in re.findall(r"<(?:p|span|a)[^>]*>(.*?)</(?:p|span|a)>", card, flags=re.S)]
            ps = [x for x in ps if x and x != dt_str and len(x) >= 4]
            # Deduplicate preserving order
            uniq: list[str] = []
            for x in ps:
                if x not in uniq:
                    uniq.append(x)
            if uniq:
                reason = uniq[0] if len(uniq) >= 2 else ""
                content = " ".join(uniq[1:]) if len(uniq) >= 2 else uniq[0]
                thoughts.append({
                    "date": dt_str,
                    "reason": reason,
                    "content": content,
                })

    return {
        "seqNo": book_meta.get("seq_no"),
        "intro": intro,
        "mindmapMarkdown": mindmap_md,
        "mindmapTree": mindmap_tree,
        "chapters": chapters,
        "quotes": quotes,
        "thoughts": thoughts,
        "fetchedAt": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
    }


class VipBooksService:
    """Cached client for vipbooks.org book catalog and structured book notes."""

    def __init__(self, data_dir: Path, allow_network: bool = True) -> None:
        self.data_dir = data_dir
        self.catalog_path = data_dir / "vipbooks_cache.json"
        self.details_path = data_dir / "vipbooks_details_cache.json"
        self.allow_network = allow_network
        self._catalog: list[dict[str, Any]] | None = None
        self._details: dict[str, dict[str, Any]] | None = None

    def _load_catalog_disk(self) -> dict[str, Any] | None:
        if not self.catalog_path.exists():
            return None
        try:
            return json.loads(self.catalog_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _save_catalog_disk(self, books: list[dict[str, Any]]) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "updatedAt": time.time(),
            "updatedAtStr": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
            "total": len(books),
            "books": books,
        }
        self.catalog_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def _fetch_all_books_remote(self) -> list[dict[str, Any]]:
        books: list[dict[str, Any]] = []
        seen: set[int] = set()
        page = 1
        total_pages = 1
        while page <= total_pages and page <= 10:
            url = f"{VIPBOOKS_BASE}/api/books?page={page}&limit=100"
            payload = json.loads(_http_get(url, timeout=18))
            pag = payload.get("pagination") or {}
            total_pages = int(pag.get("total_pages") or 1)
            for row in payload.get("data") or []:
                seq = row.get("seq_no")
                if seq is None or seq in seen:
                    continue
                seen.add(int(seq))
                books.append(row)
            page += 1
        books.sort(key=lambda x: int(x.get("seq_no") or 0), reverse=True)
        return books

    def get_all_books(self, force_refresh: bool = False) -> list[dict[str, Any]]:
        if not force_refresh and self._catalog is not None:
            return self._catalog

        disk = self._load_catalog_disk()
        if (
            not force_refresh
            and disk
            and isinstance(disk.get("books"), list)
            and disk["books"]
            and (not self.allow_network or (time.time() - float(disk.get("updatedAt") or 0)) < CATALOG_TTL_SECONDS)
        ):
            self._catalog = disk["books"]
            return self._catalog

        if self.allow_network:
            try:
                books = self._fetch_all_books_remote()
                if books:
                    self._save_catalog_disk(books)
                    self._catalog = books
                    return books
            except Exception:
                pass

        if disk and disk.get("books"):
            self._catalog = disk["books"]
            return self._catalog

        self._catalog = list(FALLBACK_BOOKS)
        return self._catalog

    def get_books_by_category(self, category_id: str) -> list[dict[str, Any]]:
        books = self.get_all_books(force_refresh=False)
        target_tag = BOOK_CATEGORY_MAP.get(category_id)
        main_tags = {"投资类", "商业类", "格局和历史类"}
        out: list[dict[str, Any]] = []
        for b in books:
            tag_names = [t.get("name", "") for t in (b.get("tags") or []) if isinstance(t, dict)]
            if target_tag is not None:
                if target_tag in tag_names:
                    out.append(b)
            else:
                if not any(t in main_tags for t in tag_names):
                    out.append(b)
        return out

    def _load_details_disk(self) -> dict[str, dict[str, Any]]:
        if self._details is not None:
            return self._details
        if self.details_path.exists():
            try:
                data = json.loads(self.details_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._details = data
                    return self._details
            except Exception:
                pass
        self._details = {}
        return self._details

    def _save_details_disk(self) -> None:
        if self._details is None:
            return
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.details_path.write_text(json.dumps(self._details, ensure_ascii=False), encoding="utf-8")

    def get_book_detail(self, category_id: str, item_id: str, force_refresh: bool = False) -> dict[str, Any]:
        # item_id format: "book-389"
        m = re.search(r"(\d+)", str(item_id))
        if not m:
            raise KeyError(f"无效的书籍标识：{item_id}")
        seq_no = int(m.group(1))

        books = self.get_all_books(force_refresh=False)
        book_meta = next((b for b in books if int(b.get("seq_no") or -1) == seq_no), None)
        if not book_meta:
            raise KeyError(f"未找到编号为 #{seq_no} 的书籍。")

        details_cache = self._load_details_disk()
        cache_key = str(seq_no)
        parsed = details_cache.get(cache_key) if not force_refresh else None

        if parsed is None and self.allow_network:
            try:
                raw_html = _http_get(f"{VIPBOOKS_BASE}/books/{seq_no}", timeout=18)
                parsed = parse_vipbooks_detail_html(raw_html, book_meta)
                details_cache[cache_key] = parsed
                self._save_details_disk()
            except Exception:
                parsed = details_cache.get(cache_key)

        if parsed is None:
            # Graceful offline fallback using catalog summary
            intro = str(book_meta.get("summary") or "").strip()
            tree = {"name": book_meta["title"], "children": [{"name": "核心提要", "children": [{"name": intro or "联网后自动加载完整脑图与金句"}]}]}
            parsed = {
                "seqNo": seq_no,
                "intro": intro,
                "mindmapMarkdown": "",
                "mindmapTree": tree,
                "chapters": _tree_to_chapters(tree, intro),
                "quotes": [],
                "thoughts": [],
                "fetchedAt": datetime.now(CST).strftime("%Y-%m-%d %H:%M"),
            }

        cat_label = BOOK_CATEGORY_LABELS.get(category_id, "读书")
        rating = book_meta.get("douban_rating")
        rating_str = f"豆瓣 {rating}" if rating else "暂无评分"
        author = str(book_meta.get("authors_text") or "未知作者").strip()
        translator = str(book_meta.get("translator_text") or "").strip()
        publisher = str(book_meta.get("publisher") or "--").strip()
        pub_year = str(book_meta.get("book_publish_year") or "--")
        duration_str = _format_duration(book_meta.get("total_audio_duration_seconds"))
        cover_rel = str(book_meta.get("cover_url") or "")
        cover_url = f"{VIPBOOKS_BASE}{cover_rel}" if cover_rel.startswith("/") else cover_rel
        tags = [t.get("name", "") for t in (book_meta.get("tags") or []) if isinstance(t, dict) and t.get("name")]

        return {
            "domain": "books",
            "domainLabel": "读书",
            "category": category_id,
            "categoryLabel": cat_label,
            "id": f"book-{seq_no}",
            "code": f"#{seq_no}",
            "title": book_meta["title"],
            "subtitle": f"{author} · {publisher}（{pub_year}）",
            "supportsRange": False,
            "isBookDetail": True,
            "dataSourceNote": f"书语随行 vipbooks.org · 编号 #{seq_no}",
            "kpis": [
                {"label": "作者", "value": author, "tone": "neutral"},
                {"label": "豆瓣评分", "value": rating_str, "tone": "accent"},
                {"label": "出版社 / 年份", "value": f"{publisher} · {pub_year}", "tone": "neutral"},
                {"label": "精讲时长 / 章节", "value": f"{duration_str} · {len(parsed.get('chapters') or [])} 节", "tone": "neutral"},
            ],
            "book": {
                "seqNo": seq_no,
                "title": book_meta["title"],
                "author": author,
                "translator": translator,
                "publisher": publisher,
                "publishYear": pub_year,
                "doubanRating": rating,
                "doubanUrl": book_meta.get("douban_url") or "",
                "coverUrl": cover_url,
                "sourceUrl": f"{VIPBOOKS_BASE}/books/{seq_no}",
                "audioDuration": duration_str,
                "publishAt": str(book_meta.get("publish_at") or "")[:10],
                "tags": tags,
                "intro": parsed.get("intro") or "",
                "mindmapTree": parsed.get("mindmapTree") or {"name": book_meta["title"], "children": []},
                "chapters": parsed.get("chapters") or [],
                "quotes": parsed.get("quotes") or [],
                "thoughts": parsed.get("thoughts") or [],
            },
            # Also provide clean text summary for AI assistant context
            "summary": parsed.get("intro") or "",
            "highlights": (parsed.get("quotes") or [])[:5],
        }
