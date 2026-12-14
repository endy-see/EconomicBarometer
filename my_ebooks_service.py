"""Personal E-book reader & cache service for Finance Fabric (`读书 → 我的`).

Scans `D:\\BaiduNetdiskDownload` (when available) for local e-books (.epub, .txt, .pdf),
incrementally parses each new/modified book into structured chapters, paragraphs, TOC,
intro, and core mindmap, and persists everything into `data/cache/my_ebooks/` so the
reader works identically offline or on another computer after cloning from GitHub.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import threading
import zipfile
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any
import xml.etree.ElementTree as ET

from llm_client import LlmConfig, LlmError, call_chat_completions

DEFAULT_SOURCE_DIR = Path(r"D:\BaiduNetdiskDownload")
SUPPORTED_EXTENSIONS = {".epub", ".txt", ".pdf"}
_SCAN_LOCK = threading.Lock()


class _ChapterHtmlParser(HTMLParser):
    """Extract clean structured blocks (headings, paragraphs, quotes) from EPUB XHTML."""

    BLOCK_TAGS = {"h1", "h2", "h3", "h4", "p", "div", "li", "blockquote"}
    SKIP_TAGS = {"script", "style", "head", "title"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict[str, str]] = []
        self._skip_depth = 0
        self._tag_stack: list[str] = []
        self._buf: list[str] = []
        self._in_quote = False

    def _flush(self) -> None:
        raw = "".join(self._buf)
        self._buf.clear()
        text = re.sub(r"\s+", " ", raw).strip()
        if not text:
            return
        cur_tag = self._tag_stack[-1] if self._tag_stack else "p"
        if cur_tag in ("h1", "h2"):
            btype = "h2"
        elif cur_tag in ("h3", "h4"):
            btype = "h3"
        elif self._in_quote or cur_tag == "blockquote":
            btype = "quote"
        else:
            btype = "p"
        self.blocks.append({"type": btype, "text": text})

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t == "br":
            self._buf.append("\n")
            return
        if t in self.BLOCK_TAGS:
            self._flush()
            self._tag_stack.append(t)
            if t == "blockquote":
                self._in_quote = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t in self.BLOCK_TAGS:
            self._flush()
            if self._tag_stack and self._tag_stack[-1] == t:
                self._tag_stack.pop()
            if t == "blockquote":
                self._in_quote = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self._buf.append(data)

    def close(self) -> None:
        self._flush()
        super().close()


def _clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(s or "")).strip()


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _book_id_for_file(filename: str) -> str:
    digest = hashlib.sha1(filename.encode("utf-8")).hexdigest()[:10]
    return f"ebook-{digest}"


def _parse_epub(file_path: Path) -> dict[str, Any]:
    """Parse an EPUB file into clean metadata, TOC, and structured chapter blocks."""
    with zipfile.ZipFile(file_path, "r") as zf:
        # 1. Locate OPF path from META-INF/container.xml
        opf_path = ""
        try:
            container_xml = ET.fromstring(zf.read("META-INF/container.xml"))
            for elem in container_xml.iter():
                if _strip_ns(elem.tag) == "rootfile" and elem.attrib.get("full-path"):
                    opf_path = elem.attrib["full-path"]
                    break
        except Exception:
            pass
        if not opf_path:
            for name in zf.namelist():
                if name.lower().endswith(".opf"):
                    opf_path = name
                    break

        opf_dir = str(PurePosixPath(opf_path).parent)
        if opf_dir == ".":
            opf_dir = ""

        def _resolve(href: str) -> str:
            clean = href.split("#", 1)[0]
            return str(PurePosixPath(opf_dir) / clean) if opf_dir else clean

        title = file_path.stem
        author = ""
        publisher = ""
        description = ""
        manifest: dict[str, tuple[str, str]] = {}  # id -> (href, media-type)
        spine_ids: list[str] = []
        ncx_href = ""

        if opf_path and opf_path in zf.namelist():
            opf_root = ET.fromstring(zf.read(opf_path))
            for elem in opf_root.iter():
                tag = _strip_ns(elem.tag)
                if tag == "title" and elem.text and elem.text.strip():
                    title = _clean_text(elem.text)
                elif tag == "creator" and elem.text and elem.text.strip() and not author:
                    author = _clean_text(elem.text)
                elif tag == "publisher" and elem.text and elem.text.strip() and not publisher:
                    publisher = _clean_text(elem.text)
                elif tag == "description" and elem.text and elem.text.strip() and not description:
                    description = _clean_text(re.sub(r"<[^>]+>", " ", elem.text))
                elif tag == "item":
                    iid = elem.attrib.get("id") or ""
                    href = elem.attrib.get("href") or ""
                    mtype = elem.attrib.get("media-type") or ""
                    if iid and href:
                        manifest[iid] = (href, mtype)
                        if "ncx" in mtype or href.lower().endswith(".ncx"):
                            ncx_href = href
                elif tag == "itemref":
                    idref = elem.attrib.get("idref") or ""
                    if idref:
                        spine_ids.append(idref)

        # 2. Extract TOC labels from toc.ncx (map normalized path -> title)
        toc_by_path: dict[str, str] = {}
        toc_order_titles: list[tuple[str, str]] = []
        if ncx_href:
            ncx_full = _resolve(ncx_href)
            if ncx_full in zf.namelist():
                try:
                    ncx_root = ET.fromstring(zf.read(ncx_full))
                    for np in ncx_root.iter():
                        if _strip_ns(np.tag) != "navPoint":
                            continue
                        lbl = ""
                        src = ""
                        for child in np:
                            ct = _strip_ns(child.tag)
                            if ct == "navLabel":
                                for t_el in child.iter():
                                    if _strip_ns(t_el.tag) == "text" and t_el.text:
                                        lbl = _clean_text(t_el.text)
                                        break
                            elif ct == "content":
                                src = child.attrib.get("src") or ""
                        if lbl and src:
                            norm = _resolve(src)
                            toc_by_path.setdefault(norm, lbl)
                            toc_order_titles.append((norm, lbl))
                except Exception:
                    pass

        # 3. Parse each spine HTML file into clean chapters
        chapters: list[dict[str, Any]] = []
        file_list = [_resolve(manifest[i][0]) for i in spine_ids if i in manifest]
        if not file_list:
            file_list = sorted(
                n for n in zf.namelist() if n.lower().endswith((".html", ".xhtml", ".htm"))
            )

        for full_name in file_list:
            if full_name not in zf.namelist():
                continue
            try:
                raw_html = zf.read(full_name).decode("utf-8", errors="replace")
            except Exception:
                continue
            parser = _ChapterHtmlParser()
            parser.feed(raw_html)
            parser.close()
            blocks = parser.blocks
            # Skip empty / cover-image-only pages
            total_chars = sum(len(b["text"]) for b in blocks)
            if total_chars < 15:
                continue

            ch_title = toc_by_path.get(full_name) or ""
            if not ch_title:
                first_h = next((b["text"] for b in blocks if b["type"] in ("h2", "h3")), "")
                ch_title = first_h[:60] if first_h else f"第 {len(chapters) + 1} 节"

            # Avoid duplicating the chapter title as the very first heading block if identical
            if blocks and blocks[0]["type"] in ("h2", "h3") and _clean_text(blocks[0]["text"]) == _clean_text(ch_title):
                blocks = blocks[1:]
                if not blocks:
                    continue

            word_count = sum(len(b["text"]) for b in blocks)
            chapters.append({
                "index": len(chapters) + 1,
                "id": f"ch-{len(chapters) + 1}",
                "title": ch_title,
                "wordCount": word_count,
                "blocks": blocks,
            })

    total_words = sum(c["wordCount"] for c in chapters)
    intro = description
    if not intro and chapters:
        # Derive a clean intro from the preface/first substantive paragraphs
        sample_paras: list[str] = []
        for ch in chapters[:3]:
            for b in ch["blocks"]:
                if b["type"] == "p" and len(b["text"]) >= 30:
                    sample_paras.append(b["text"])
                if len("".join(sample_paras)) >= 260:
                    break
            if len("".join(sample_paras)) >= 260:
                break
        intro = " ".join(sample_paras)[:360] + ("…" if len(" ".join(sample_paras)) > 360 else "")

    return {
        "title": title,
        "author": author or "未署名",
        "publisher": publisher or "本地电子书",
        "format": "EPUB",
        "wordCount": total_words,
        "chapterCount": len(chapters),
        "intro": intro,
        "chapters": chapters,
    }


def _parse_txt(file_path: Path) -> dict[str, Any]:
    """Parse a plain-text e-book (.txt) into chapters and paragraph blocks."""
    raw = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            raw = file_path.read_text(encoding=enc)
            break
        except Exception:
            continue
    lines = [ln.strip() for ln in raw.splitlines()]
    ch_pat = re.compile(r"^(第[零一二三四五六七八九十百千万0-9]+[章节回卷部篇].*|Chapter\s+\d+.*)$", re.I)

    chapters: list[dict[str, Any]] = []
    cur_title = "正文"
    cur_blocks: list[dict[str, str]] = []

    def _commit() -> None:
        if cur_blocks:
            wc = sum(len(b["text"]) for b in cur_blocks)
            chapters.append({
                "index": len(chapters) + 1,
                "id": f"ch-{len(chapters) + 1}",
                "title": cur_title,
                "wordCount": wc,
                "blocks": list(cur_blocks),
            })
            cur_blocks.clear()

    for ln in lines:
        if not ln:
            continue
        if ch_pat.match(ln) and len(ln) <= 60:
            _commit()
            cur_title = ln
        else:
            cur_blocks.append({"type": "p", "text": ln})
    _commit()

    # If book had no chapter headings and is long, split into ~3500-char sections
    if len(chapters) == 1 and chapters[0]["wordCount"] > 6000:
        all_blocks = chapters[0]["blocks"]
        chapters = []
        buf: list[dict[str, str]] = []
        acc = 0
        for b in all_blocks:
            buf.append(b)
            acc += len(b["text"])
            if acc >= 3500:
                chapters.append({
                    "index": len(chapters) + 1,
                    "id": f"ch-{len(chapters) + 1}",
                    "title": f"第 {len(chapters) + 1} 部分",
                    "wordCount": acc,
                    "blocks": list(buf),
                })
                buf.clear()
                acc = 0
        if buf:
            chapters.append({
                "index": len(chapters) + 1,
                "id": f"ch-{len(chapters) + 1}",
                "title": f"第 {len(chapters) + 1} 部分",
                "wordCount": acc,
                "blocks": list(buf),
            })

    total_words = sum(c["wordCount"] for c in chapters)
    intro = " ".join(b["text"] for b in (chapters[0]["blocks"][:3] if chapters else []))[:320]
    return {
        "title": file_path.stem,
        "author": "本地电子书",
        "publisher": "TXT 文本",
        "format": "TXT",
        "wordCount": total_words,
        "chapterCount": len(chapters),
        "intro": intro,
        "chapters": chapters,
    }


def _parse_pdf(file_path: Path) -> dict[str, Any]:
    """Best-effort PDF text extraction when pypdf or pymupdf is installed."""
    chapters: list[dict[str, Any]] = []
    try:
        import pypdf  # type: ignore
        reader = pypdf.PdfReader(str(file_path))
        chunk_size = 10
        for start in range(0, len(reader.pages), chunk_size):
            end = min(len(reader.pages), start + chunk_size)
            blocks: list[dict[str, str]] = []
            for p_idx in range(start, end):
                txt = (reader.pages[p_idx].extract_text() or "").strip()
                for para in re.split(r"\n{2,}", txt):
                    clean = _clean_text(para)
                    if clean:
                        blocks.append({"type": "p", "text": clean})
            if blocks:
                chapters.append({
                    "index": len(chapters) + 1,
                    "id": f"ch-{len(chapters) + 1}",
                    "title": f"第 {start + 1}–{end} 页",
                    "wordCount": sum(len(b["text"]) for b in blocks),
                    "blocks": blocks,
                })
    except Exception:
        chapters.append({
            "index": 1,
            "id": "ch-1",
            "title": "PDF 文本提示",
            "wordCount": 40,
            "blocks": [{"type": "p", "text": f"当前环境未安装 pypdf，暂无法提取 {file_path.name} 的正文文本。"}],
        })
    total_words = sum(c["wordCount"] for c in chapters)
    intro = " ".join(b["text"] for b in (chapters[0]["blocks"][:2] if chapters else []))[:300]
    return {
        "title": file_path.stem,
        "author": "本地电子书",
        "publisher": "PDF 文档",
        "format": "PDF",
        "wordCount": total_words,
        "chapterCount": len(chapters),
        "intro": intro,
        "chapters": chapters,
    }


def _build_heuristic_mindmap(title: str, chapters: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a clean, structured ECharts mindmap tree from book chapters & opening takeaways."""
    # Filter out boilerplate front/back matter when building mindmap branches
    skip_kw = ("版权", "封面", "目录", "扉页", "出版说明", "封底")
    core_chs = [c for c in chapters if not any(k in c["title"] for k in skip_kw)] or chapters

    # Group into 4-6 balanced top-level branches if there are many chapters
    if len(core_chs) <= 8:
        children = []
        for ch in core_chs:
            sub_pts: list[dict[str, Any]] = []
            for b in ch["blocks"]:
                if b["type"] in ("h2", "h3") and len(b["text"]) <= 36:
                    sub_pts.append({"name": b["text"]})
                elif b["type"] == "p" and len(b["text"]) >= 25 and len(sub_pts) < 2:
                    sent = re.split(r"[。！？]", b["text"])[0].strip()
                    if 8 <= len(sent) <= 44:
                        sub_pts.append({"name": sent})
                if len(sub_pts) >= 3:
                    break
            children.append({"name": ch["title"][:28], "children": sub_pts[:3]})
        return {"name": title, "children": children}

    # Group many chapters into ~6 thematic sections
    group_size = max(2, (len(core_chs) + 5) // 6)
    branches: list[dict[str, Any]] = []
    for i in range(0, len(core_chs), group_size):
        grp = core_chs[i : i + group_size]
        label = f"第{i + 1}–{i + len(grp)}篇：{grp[0]['title'][:14]}"
        branches.append({
            "name": label,
            "children": [{"name": ch["title"][:28]} for ch in grp],
        })
    return {"name": title, "children": branches}


class MyEbooksService:
    """Scans local e-book directory, caches parsed books to `data/cache/my_ebooks/`, and serves offline."""

    def __init__(
        self,
        cache_dir: Path,
        source_dir: Path = DEFAULT_SOURCE_DIR,
    ) -> None:
        self.cache_dir = cache_dir
        self.source_dir = source_dir
        self.index_path = self.cache_dir / "index.json"
        self.bookmarks_path = self.cache_dir / "bookmarks.json"
        self.notes_path = self.cache_dir / "notes.json"

    def get_notes(self, book_id: str) -> list[dict[str, Any]]:
        all_notes = self._read_json(self.notes_path)
        if not isinstance(all_notes, dict):
            return []
        items = all_notes.get(book_id)
        return list(items) if isinstance(items, list) else []

    def add_note(self, book_id: str, note: dict[str, Any]) -> dict[str, Any]:
        text = str(note.get("text") or "").strip()
        if not text:
            raise ValueError("笔记内容不能为空。")
        with _SCAN_LOCK:
            all_notes = self._read_json(self.notes_path)
            if not isinstance(all_notes, dict):
                all_notes = {}
            book_notes = list(all_notes.get(book_id) or [])
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            nid = "note-" + hashlib.sha1(f"{book_id}:{now_str}:{len(book_notes)}:{text[:40]}".encode("utf-8")).hexdigest()[:10]
            record = {
                "id": nid,
                "chapterIdx": max(1, int(note.get("chapterIdx") or 1)),
                "chapterTitle": str(note.get("chapterTitle") or "")[:80],
                "pageNo": max(1, int(note.get("pageNo") or 1)),
                "text": text[:2000],
                "createdAt": now_str,
            }
            if "start" in note or "end" in note:
                start, end = note.get("start"), note.get("end")
                if type(start) is not int or type(end) is not int or not 0 <= start < end:
                    raise ValueError("笔记原文位置无效。")
                record.update(start=start, end=end)
            book_notes.append(record)
            book_notes.sort(key=lambda x: (int(x.get("chapterIdx") or 1), int(x.get("pageNo") or 1), x.get("start", float("inf"))))
            all_notes[book_id] = book_notes
            self._write_json(self.notes_path, all_notes)
            return record

    def delete_note(self, book_id: str, note_id: str) -> bool:
        with _SCAN_LOCK:
            all_notes = self._read_json(self.notes_path)
            if not isinstance(all_notes, dict):
                return False
            book_notes = list(all_notes.get(book_id) or [])
            next_notes = [n for n in book_notes if n.get("id") != note_id]
            if len(next_notes) == len(book_notes):
                return False
            all_notes[book_id] = next_notes
            self._write_json(self.notes_path, all_notes)
            return True

    def get_bookmark(self, book_id: str) -> dict[str, Any] | None:
        all_bm = self._read_json(self.bookmarks_path)
        if not isinstance(all_bm, dict):
            return None
        bm = all_bm.get(book_id)
        return dict(bm) if isinstance(bm, dict) else None

    def save_bookmark(self, book_id: str, bookmark: dict[str, Any] | None) -> dict[str, Any] | None:
        with _SCAN_LOCK:
            all_bm = self._read_json(self.bookmarks_path)
            if not isinstance(all_bm, dict):
                all_bm = {}
            if bookmark is None:
                all_bm.pop(book_id, None)
                saved = None
            else:
                saved = {
                    "pageIdx": max(0, int(bookmark.get("pageIdx") or 0)),
                    "chapterIdx": max(1, int(bookmark.get("chapterIdx") or 1)),
                    "chapterTitle": str(bookmark.get("chapterTitle") or "")[:80],
                    "mode": "scroll" if bookmark.get("mode") == "scroll" else "page",
                    "totalPages": max(1, int(bookmark.get("totalPages") or 1)),
                    "savedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
                }
                all_bm[book_id] = saved
            self._write_json(self.bookmarks_path, all_bm)
            return saved

    def _read_json(self, path: Path) -> Any:
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    def _parse_file(self, file_path: Path) -> dict[str, Any]:
        ext = file_path.suffix.lower()
        if ext == ".epub":
            return _parse_epub(file_path)
        if ext == ".txt":
            return _parse_txt(file_path)
        return _parse_pdf(file_path)

    def sync_cache(self) -> list[dict[str, Any]]:
        """Incrementally sync ebooks from `source_dir` into `cache_dir` (safe offline fallback)."""
        with _SCAN_LOCK:
            existing_index: list[dict[str, Any]] = self._read_json(self.index_path) or []
            by_id: dict[str, dict[str, Any]] = {
                str(it["id"]): it for it in existing_index if isinstance(it, dict) and it.get("id")
            }

            if not self.source_dir.is_dir():
                return sorted(by_id.values(), key=lambda x: x.get("title", ""))

            # Scan all supported ebook files in source_dir (top-level & subfolders)
            found_files = sorted(
                (p for p in self.source_dir.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS),
                key=lambda p: p.name,
            )

            changed = False
            for fpath in found_files:
                rel_name = str(fpath.relative_to(self.source_dir))
                bid = _book_id_for_file(rel_name)
                stat = fpath.stat()
                mtime = round(stat.st_mtime, 2)
                size_mb = round(stat.st_size / (1024 * 1024), 2)
                detail_path = self.cache_dir / f"{bid}.json"

                old = by_id.get(bid)
                if (
                    old
                    and old.get("mtime") == mtime
                    and old.get("fileSizeMb") == size_mb
                    and detail_path.is_file()
                ):
                    continue

                try:
                    parsed = self._parse_file(fpath)
                except Exception:
                    continue

                # Preserve any previously LLM-enriched intro/mindmap if book file was re-indexed
                old_detail = self._read_json(detail_path) or {}
                mindmap = old_detail.get("mindmap") or _build_heuristic_mindmap(parsed["title"], parsed["chapters"])
                intro = old_detail.get("intro") or parsed["intro"]

                toc = [
                    {
                        "index": ch["index"],
                        "id": ch["id"],
                        "title": ch["title"],
                        "wordCount": ch["wordCount"],
                    }
                    for ch in parsed["chapters"]
                ]
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                detail_payload = {
                    "id": bid,
                    "title": parsed["title"],
                    "author": parsed["author"],
                    "publisher": parsed["publisher"],
                    "format": parsed["format"],
                    "sourceFile": rel_name,
                    "fileSizeMb": size_mb,
                    "mtime": mtime,
                    "wordCount": parsed["wordCount"],
                    "chapterCount": parsed["chapterCount"],
                    "intro": intro,
                    "toc": toc,
                    "mindmap": mindmap,
                    "llmEnriched": bool(old_detail.get("llmEnriched", False)),
                    "updatedAt": now_str,
                    "chapters": parsed["chapters"],
                }
                self._write_json(detail_path, detail_payload)

                by_id[bid] = {
                    "id": bid,
                    "title": parsed["title"],
                    "author": parsed["author"],
                    "publisher": parsed["publisher"],
                    "format": parsed["format"],
                    "sourceFile": rel_name,
                    "fileSizeMb": size_mb,
                    "mtime": mtime,
                    "wordCount": parsed["wordCount"],
                    "chapterCount": parsed["chapterCount"],
                    "intro": intro[:180],
                    "updatedAt": now_str,
                }
                changed = True

            items = sorted(by_id.values(), key=lambda x: x.get("title", ""))
            if changed or not self.index_path.is_file():
                self._write_json(self.index_path, items)
            return items

    def get_catalog_items(self) -> list[dict[str, Any]]:
        books = self.sync_cache()
        out: list[dict[str, Any]] = []
        for b in books:
            wc_wan = round((b.get("wordCount") or 0) / 10000.0, 1)
            out.append({
                "id": b["id"],
                "code": b.get("format", "EPUB"),
                "name": b["title"],
                "meta": f"{b.get('author') or '本地电子书'} · {b.get('chapterCount', 0)} 章 · 约 {wc_wan} 万字",
                "value": f"{b.get('fileSizeMb', 0):.2f}MB",
                "changePct": 0.0,
                "subBadge": b.get("format", "EPUB"),
            })
        return out

    def get_ebook_detail(self, book_id: str) -> dict[str, Any]:
        self.sync_cache()
        detail_path = self.cache_dir / f"{book_id}.json"
        data = self._read_json(detail_path)
        if not data:
            raise KeyError(f"未找到本地电子书：{book_id}")

        wc_wan = round((data.get("wordCount") or 0) / 10000.0, 1)
        return {
            "id": data["id"],
            "domain": "books",
            "domainLabel": "读书",
            "category": "my-ebooks",
            "categoryLabel": "我的",
            "viewType": "my-ebook",
            "isMyEbook": True,
            "supportsRange": False,
            "code": f"{data.get('format', 'EPUB')} · {data.get('chapterCount', 0)} 章",
            "title": data["title"],
            "subtitle": f"作者：{data.get('author') or '--'} · 约 {wc_wan} 万字 · 已缓存至 data/cache/my_ebooks/{data['id']}.json",
            "dataSourceNote": f"本地电子书缓存（来源：{data.get('sourceFile', '--')} · 支持断网与跨机同步阅读）",
            "kpis": [
                {"label": "作者", "value": data.get("author") or "--", "tone": "neutral"},
                {"label": "章节数", "value": f"{data.get('chapterCount', 0)} 章", "tone": "neutral"},
                {"label": "全书字数", "value": f"约 {wc_wan} 万字", "tone": "neutral"},
                {"label": "资源格式", "value": f"{data.get('format', 'EPUB')} · {data.get('fileSizeMb', 0):.2f}MB", "tone": "neutral"},
            ],
            "bookmark": self.get_bookmark(book_id),
            "notes": self.get_notes(book_id),
            "ebook": data,
        }

    def enrich_with_llm(self, book_id: str, config: LlmConfig) -> dict[str, Any]:
        """Optionally enrich book intro & structured core mindmap via LLM and persist to cache."""
        detail_path = self.cache_dir / f"{book_id}.json"
        data = self._read_json(detail_path)
        if not data:
            raise KeyError(f"未找到本地电子书：{book_id}")
        if not config.configured:
            return data

        toc_text = "\n".join(f"{c['index']}. {c['title']}" for c in (data.get("toc") or [])[:50])
        sample_text = "\n".join(
            b["text"][:160]
            for ch in (data.get("chapters") or [])[:6]
            for b in (ch.get("blocks") or [])[:2]
            if b.get("type") == "p"
        )[:2200]

        prompt = (
            f"请根据以下电子书《{data['title']}》（作者：{data.get('author', '')}）的目录与节选，生成严格 JSON：\n"
            f"1. intro：200~320字客观精炼的内容简介（阐述全书核心主题、写作脉络与阅读价值）；\n"
            f"2. mindmap：核心要点脑图树结构 {{\"name\": \"{data['title']}\", \"children\": [{{\"name\": \"一级主题\", \"children\": [{{\"name\": \"核心要点\"}}]}}]}}，"
            f"包含 4~6 个一级核心模块，每个模块下 3~5 个精炼二级要点（每个要点不超过22字）。\n"
            f"只输出纯 JSON，不要附加 markdown 代码块标记。\n\n"
            f"【目录】\n{toc_text}\n\n【内容节选】\n{sample_text}"
        )
        try:
            res = call_chat_completions(
                [
                    {"role": "system", "content": "你是资深图书编辑与知识管理专家，只返回合法 UTF-8 JSON。"},
                    {"role": "user", "content": prompt},
                ],
                config,
                timeout_s=60.0,
            )
            raw = res["content"].strip()
            m = re.search(r"\{[\s\S]*\}", raw)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed.get("intro"), str) and len(parsed["intro"].strip()) >= 30:
                    data["intro"] = parsed["intro"].strip()
                if isinstance(parsed.get("mindmap"), dict) and parsed["mindmap"].get("children"):
                    data["mindmap"] = parsed["mindmap"]
                data["llmEnriched"] = True
                data["updatedAt"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                self._write_json(detail_path, data)
                # Also update intro in index.json
                idx = self._read_json(self.index_path) or []
                for it in idx:
                    if it.get("id") == book_id:
                        it["intro"] = data["intro"][:180]
                self._write_json(self.index_path, idx)
        except (LlmError, ValueError, KeyError):
            pass
        return data
