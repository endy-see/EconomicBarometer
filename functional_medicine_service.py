"""Authoritative Open Access Functional Medicine paper discovery, local download, and Chinese translation/AI interpretation.

Sources:
- Europe PMC REST API (EMBL-EBI / NIH PubMed Central / WHO): Open Access peer-reviewed papers sorted by citation count.
- NCBI E-utilities PMC efetch XML (with Europe PMC fullTextXML fallback): legal Open Access full-text JATS XML downloaded to ./papers/.
"""

from __future__ import annotations

import json
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from llm_client import LlmConfig, LlmError, call_chat_completions
from paper_media_service import PaperMediaService

USER_AGENT = "FinanceFabric/1.0 (+https://europepmc.org/)"
EUROPEPMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
NCBI_EFETCH_PMC_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
EUROPEPMC_FULLTEXT_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"

GROUP_DEFINITIONS: list[dict[str, str]] = [
    {"id": "pregnancy", "label": "孕期", "enLabel": "Pregnancy & Maternal"},
    {"id": "child", "label": "幼儿", "enLabel": "Infant & Early Childhood"},
    {"id": "adult", "label": "成人", "enLabel": "Adult Functional & Lifestyle Medicine"},
]

GROUP_LABEL_MAP = {g["id"]: g["label"] for g in GROUP_DEFINITIONS}

GROUP_QUERY_FRAGMENTS: dict[str, str] = {
    "pregnancy": (
        '(TITLE:"pregnancy" OR TITLE:"maternal" OR TITLE:"prenatal" OR TITLE:"gestational") '
        'AND (ABSTRACT:"microbiome" OR ABSTRACT:"microbiota" OR ABSTRACT:"nutrition" '
        'OR ABSTRACT:"micronutrient" OR ABSTRACT:"vitamin D" OR ABSTRACT:"omega-3" '
        'OR ABSTRACT:"folate" OR ABSTRACT:"functional medicine" OR ABSTRACT:"lifestyle") '
        'AND NOT (TITLE:"mice" OR TITLE:"mouse" OR TITLE:"rat" OR TITLE:"porcine" '
        'OR TITLE:"bovine" OR TITLE:"sow" OR TITLE:"sheep")'
    ),
    "child": (
        '(TITLE:"infant" OR TITLE:"infants" OR TITLE:"childhood" OR TITLE:"pediatric" '
        'OR TITLE:"children" OR TITLE:"early-life" OR TITLE:"toddler") '
        'AND (ABSTRACT:"microbiome" OR ABSTRACT:"microbiota" OR ABSTRACT:"nutrition" '
        'OR ABSTRACT:"probiotic" OR ABSTRACT:"vitamin" OR ABSTRACT:"neurodevelopment" '
        'OR ABSTRACT:"allergy" OR ABSTRACT:"immune") '
        'AND NOT (TITLE:"poultry" OR TITLE:"piglet" OR TITLE:"broiler" '
        'OR TITLE:"mice" OR TITLE:"calf" OR TITLE:"lamb")'
    ),
    "adult": (
        '(TITLE:"gut microbiota" OR TITLE:"gut-brain axis" OR TITLE:"metabolic health" '
        'OR TITLE:"insulin resistance" OR TITLE:"functional medicine" OR TITLE:"lifestyle medicine" '
        'OR TITLE:"chronic inflammation" OR TITLE:"intermittent fasting" OR TITLE:"circadian") '
        'AND NOT (TITLE:"mice" OR TITLE:"mouse" OR TITLE:"rat" OR TITLE:"poultry" '
        'OR TITLE:"broiler" OR TITLE:"zebrafish" OR TITLE:"pig")'
    ),
}

# Offline fallback seed metadata (used only when allow_network=False and no local cache exists)
OFFLINE_SEED_GROUPS: dict[str, list[dict[str, Any]]] = {
    "pregnancy": [
        {
            "pmcid": "PMC12064790",
            "pmid": "40346000",
            "doi": "10.1038/s41467-025-00001-x",
            "title": "Maternal gut microbiota influences immune activation at the maternal-fetal interface.",
            "authors": "Example Maternal Microbiome Consortium",
            "journal": "Nature Communications",
            "pubDate": "2025-05-09",
            "pubYear": "2025",
            "citedByCount": 48,
            "language": "eng",
            "isOpenAccess": True,
            "abstract": "Maternal gut microbiota regulates immune homeostasis and metabolic signaling during pregnancy, shaping fetal immune maturation and maternal-fetal tolerance.",
            "subGroup": "pregnancy",
            "isNew": False,
        },
    ],
    "child": [
        {
            "pmcid": "PMC11810090",
            "pmid": "39918000",
            "doi": "10.1080/19490976.2025.00001",
            "title": "Early life gut microbiome and its impact on childhood health and chronic conditions.",
            "authors": "Example Pediatric Microbiome Group",
            "journal": "Gut Microbes",
            "pubDate": "2025-02-07",
            "pubYear": "2025",
            "citedByCount": 62,
            "language": "eng",
            "isOpenAccess": True,
            "abstract": "Early-life gut microbiota colonization plays a decisive role in immune education, barrier maturation, and long-term risk of allergic and metabolic disorders in childhood.",
            "subGroup": "child",
            "isNew": False,
        },
    ],
    "adult": [
        {
            "pmcid": "PMC11970326",
            "pmid": "40050000",
            "doi": "10.1016/j.xcrm.2025.00001",
            "title": "The gut microbiota-immune-brain axis: Therapeutic implications.",
            "authors": "Example Functional Medicine Review Group",
            "journal": "Cell Reports Medicine",
            "pubDate": "2025-03-06",
            "pubYear": "2025",
            "citedByCount": 286,
            "language": "eng",
            "isOpenAccess": True,
            "abstract": "Bidirectional communication across the gut microbiota-immune-brain axis links dietary, microbial, and inflammatory states to adult metabolic and neuropsychiatric health.",
            "subGroup": "adult",
            "isNew": False,
        },
    ],
}

PAPER_TRANSLATE_SYSTEM_PROMPT = "\n".join([
    "你是资深医学与功能医学学术翻译及临床研究解读专家。",
    "请严格依据用户提供的论文原文（标题、摘要与正文核心章节），输出一个**合法的 JSON 对象**（不要使用 markdown 代码块包裹，直接输出纯 JSON），包含以下字段：",
    '- "zhTitle": string，准确、专业的中文论文标题；',
    '- "zhAbstract": string，忠实、流畅的中文摘要完整翻译；',
    '- "zhSections": array，每个元素为 {"heading": "中文小节标题", "content": "该章节核心内容的中文精译（忠实原文，条理清晰）"}，覆盖主要正文章节（最多 6 个核心章节）；',
    '- "aiInterpretation": string，使用清晰的分点 Markdown 编写《功能医学 AI 深度解读》，包含：',
    "  1. **核心结论与临床亮点**（为什么这篇论文受关注）；",
    "  2. **生物学机制与证据强度**（综述/队列/RCT 等研究类型及关键机制）；",
    "  3. **面向目标人群的实践启发**（营养素、肠道微生态、饮食或生活方式干预方向，客观严谨）；",
    "  4. **研究局限与安全边界**（避免夸大，注明临床决策须遵医嘱）。",
    "严禁编造原文未提及的数据或结论。",
])

PAPER_INTERPRET_ZH_SYSTEM_PROMPT = "\n".join([
    "你是资深功能医学临床研究解读专家。论文原文已是中文，无需翻译。",
    "请基于提供的中文论文内容，输出清晰的 Markdown 格式《功能医学 AI 深度解读》，包含：",
    "1. **核心结论与临床亮点**；",
    "2. **生物学机制与证据强度**；",
    "3. **面向目标人群的营养与生活方式实践启发**；",
    "4. **研究局限与安全边界**（注明临床决策须遵医嘱）。",
])


def _http_get_text(url: str, timeout: int = 25) -> str:
    req = urllib_request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/xml, text/xml, */*",
        },
    )
    with urllib_request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _detect_is_chinese(language: str, title: str, abstract: str) -> bool:
    lang = (language or "").strip().lower()
    if lang in ("zh", "chi", "zho", "chinese"):
        return True
    sample = f"{title} {abstract}"
    if not sample.strip():
        return False
    cjk_count = sum(1 for ch in sample if "\u4e00" <= ch <= "\u9fff")
    return cjk_count >= 12 and (cjk_count / max(1, len(sample))) >= 0.25


def _parse_jats_xml(xml_text: str) -> dict[str, Any]:
    """Parse PMC JATS XML into clean structured abstract and body sections."""
    root = ET.fromstring(xml_text)

    # Extract title
    title_el = root.find(".//article-meta/title-group/article-title")
    title = _clean_text("".join(title_el.itertext())) if title_el is not None else ""

    # Extract abstract paragraphs
    abstract_parts: list[str] = []
    for abs_el in root.findall(".//article-meta/abstract"):
        for p in abs_el.findall(".//p"):
            txt = _clean_text("".join(p.itertext()))
            if txt:
                abstract_parts.append(txt)
    if not abstract_parts:
        abs_el = root.find(".//article-meta/abstract")
        if abs_el is not None:
            txt = _clean_text("".join(abs_el.itertext()))
            if txt:
                abstract_parts.append(txt)

    # Extract body sections
    sections: list[dict[str, Any]] = []
    body = root.find(".//body")
    if body is not None:
        top_secs = body.findall("sec")
        if top_secs:
            for idx, sec in enumerate(top_secs[:18]):
                t_el = sec.find("title")
                heading = _clean_text("".join(t_el.itertext())) if t_el is not None else f"Section {idx + 1}"
                paras: list[str] = []
                for p in sec.findall(".//p"):
                    txt = _clean_text("".join(p.itertext()))
                    if txt and len(txt) >= 20:
                        paras.append(txt)
                if paras:
                    sections.append({"heading": heading, "paragraphs": paras[:14]})
        else:
            paras = [_clean_text("".join(p.itertext())) for p in body.findall("p")]
            paras = [p for p in paras if len(p) >= 20]
            if paras:
                sections.append({"heading": "Full Text", "paragraphs": paras[:25]})

    return {
        "title": title,
        "abstractParagraphs": abstract_parts,
        "sections": sections,
    }


def _strip_html_tags(raw: str) -> str:
    return _clean_text(re.sub(r"<[^>]+>", " ", raw or ""))


def fetch_europepmc_papers(
    group_id: str,
    start_date: str,
    end_date: str,
    page_size: int = 15,
    sort: str = "CITED desc",
) -> list[dict[str, Any]]:
    """Query Europe PMC for Open Access full-text papers in the date window."""
    frag = GROUP_QUERY_FRAGMENTS[group_id]
    query = f"(OPEN_ACCESS:y) AND (HAS_FT:y) AND (FIRST_PDATE:[{start_date} TO {end_date}]) AND ({frag})"
    params = urllib_parse.urlencode({
        "query": query,
        "format": "json",
        "pageSize": str(page_size),
        "sort": sort,
        "resultType": "lite",
    })
    url = f"{EUROPEPMC_SEARCH_URL}?{params}"
    payload = json.loads(_http_get_text(url, timeout=25))
    results = (payload.get("resultList") or {}).get("result") or []
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for r in results:
        pmcid = str(r.get("pmcid") or "").strip().upper()
        if not pmcid or pmcid in seen_ids:
            continue
        seen_ids.add(pmcid)
        journal = (
            ((r.get("journalInfo") or {}).get("journal") or {}).get("title")
            or r.get("journalTitle")
            or "Peer-Reviewed Journal"
        )
        title = _strip_html_tags(str(r.get("title") or ""))
        abstract = _strip_html_tags(str(r.get("abstractText") or ""))
        if not title:
            continue
        out.append({
            "pmcid": pmcid,
            "pmid": str(r.get("pmid") or "").strip(),
            "doi": str(r.get("doi") or "").strip(),
            "title": title,
            "authors": _clean_text(str(r.get("authorString") or "")),
            "journal": _clean_text(str(journal)),
            "pubDate": str(r.get("firstPublicationDate") or r.get("pubYear") or ""),
            "pubYear": str(r.get("pubYear") or ""),
            "citedByCount": int(r.get("citedByCount") or 0),
            "language": str(r.get("language") or "eng"),
            "isOpenAccess": True,
            "abstract": abstract,
            "subGroup": group_id,
            "isNew": False,
        })
    return out


def fetch_pmc_fulltext_xml(pmcid: str) -> str:
    """Download official Open Access JATS XML from NCBI PMC (fast) with Europe PMC fallback."""
    numeric_id = re.sub(r"^PMC", "", pmcid.strip().upper())
    urls = [
        f"{NCBI_EFETCH_PMC_URL}?db=pmc&id={numeric_id}&retmode=xml",
        EUROPEPMC_FULLTEXT_URL.format(pmcid=pmcid.strip().upper()),
    ]
    last_err: Exception | None = None
    for url in urls:
        try:
            text = _http_get_text(url, timeout=25)
            if text and "<article" in text:
                return text
        except Exception as exc:
            last_err = exc
    if last_err:
        raise last_err
    raise RuntimeError(f"未能下载 {pmcid} 的全文 XML。")


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except ValueError:
            return None
    return None


class FunctionalMedicineService:
    """Manages functional medicine Open Access paper catalog, local downloads, and translations."""

    def __init__(self, papers_dir: Path, allow_network: bool = True) -> None:
        self.papers_dir = papers_dir
        self.papers_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.papers_dir / "catalog_index.json"
        self.allow_network = allow_network
        self._lock = threading.RLock()
        self._bg_lock = threading.Lock()
        self._bg_thread: threading.Thread | None = None
        self._bg_state: dict[str, Any] = {
            "running": False,
            "total": 0,
            "completed": 0,
            "failed": 0,
            "newlyTranslated": [],
        }
        self._paper_locks: dict[str, threading.Lock] = {}
        self._catalog: dict[str, Any] = self._read_json(self.index_path)
        self.media = PaperMediaService(self.papers_dir)

    def _get_paper_lock(self, pmcid: str) -> threading.Lock:
        key = pmcid.strip().upper()
        with self._bg_lock:
            if key not in self._paper_locks:
                self._paper_locks[key] = threading.Lock()
            return self._paper_locks[key]

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _write_json(path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    def _is_catalog_populated(self) -> bool:
        groups = self._catalog.get("groups")
        if not isinstance(groups, dict):
            return False
        return all(isinstance(groups.get(g["id"]), list) and len(groups.get(g["id"])) > 0 for g in GROUP_DEFINITIONS)

    def ensure_catalog_loaded(self, force_refresh: bool = False) -> dict[str, Any]:
        """Load or incrementally update the 3-group Open Access functional medicine catalog.

        - First time (no previous lastUpdatedDate): queries the last 2 years.
        - Subsequent refreshes (force_refresh=True): queries from lastUpdatedDate to today and merges new papers.
        """
        with self._lock:
            if not force_refresh and self._is_catalog_populated():
                return self._catalog

            if not self.allow_network:
                if self._is_catalog_populated():
                    return self._catalog
                today_iso = date.today().isoformat()
                two_years_ago = (date.today() - timedelta(days=730)).isoformat()
                self._catalog = {
                    "updatedAt": time.time(),
                    "updatedAtStr": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "lastUpdatedDate": today_iso,
                    "windowStart": two_years_ago,
                    "windowMode": "最近2年（离线内置示例）",
                    "groups": json.loads(json.dumps(OFFLINE_SEED_GROUPS)),
                }
                return self._catalog

            today_iso = date.today().isoformat()
            prev_updated = str(self._catalog.get("lastUpdatedDate") or "").strip()
            existing_groups: dict[str, list[dict[str, Any]]] = (
                self._catalog.get("groups") if isinstance(self._catalog.get("groups"), dict) else {}
            )
            dismissed_ids = {
                str(x).strip().upper()
                for x in (self._catalog.get("dismissedIds") or [])
                if str(x).strip()
            }

            # Determine query window: incremental since last update, or last 2 years on initial load
            is_incremental = bool(prev_updated and self._is_catalog_populated() and prev_updated < today_iso)
            start_date = prev_updated if is_incremental else (date.today() - timedelta(days=730)).isoformat()
            window_mode = (
                f"增量更新：{start_date} 至 {today_iso}"
                if is_incremental
                else f"近2年高关注前沿论文：{start_date} 至 {today_iso}"
            )

            fetched: dict[str, list[dict[str, Any]]] = {}
            with ThreadPoolExecutor(max_workers=3) as pool:
                futs = {
                    g["id"]: pool.submit(
                        fetch_europepmc_papers,
                        g["id"],
                        start_date,
                        today_iso,
                        20,
                        "P_PDATE_D desc" if is_incremental else "CITED desc",
                    )
                    for g in GROUP_DEFINITIONS
                }
                for gid, fut in futs.items():
                    try:
                        fetched[gid] = fut.result()
                    except Exception:
                        fetched[gid] = []

            merged_groups: dict[str, list[dict[str, Any]]] = {}
            for g in GROUP_DEFINITIONS:
                gid = g["id"]
                new_list = [p for p in (fetched.get(gid) or []) if str(p.get("pmcid") or "").upper() not in dismissed_ids]
                old_list = [p for p in (existing_groups.get(gid) or []) if str(p.get("pmcid") or "").upper() not in dismissed_ids]
                if is_incremental:
                    old_ids = {p["pmcid"] for p in old_list}
                    marked_old = [{**p, "isNew": False} for p in old_list]
                    brand_new = [{**p, "isNew": True} for p in new_list if p["pmcid"] not in old_ids]
                    # Also update citation counts for matching existing papers
                    new_by_id = {p["pmcid"]: p for p in new_list}
                    for item in marked_old:
                        if item["pmcid"] in new_by_id:
                            item["citedByCount"] = max(item.get("citedByCount", 0), new_by_id[item["pmcid"]].get("citedByCount", 0))
                    combined = brand_new + marked_old
                    merged_groups[gid] = combined[:20] if combined else list(OFFLINE_SEED_GROUPS[gid])
                else:
                    if new_list:
                        merged_groups[gid] = new_list
                    elif old_list:
                        merged_groups[gid] = old_list
                    else:
                        merged_groups[gid] = list(OFFLINE_SEED_GROUPS[gid])

            self._catalog = {
                "updatedAt": time.time(),
                "updatedAtStr": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "lastUpdatedDate": today_iso,
                "windowStart": start_date,
                "windowMode": window_mode,
                "dismissedIds": sorted(dismissed_ids),
                "groups": merged_groups,
            }
            self._write_json(self.index_path, self._catalog)
            return self._catalog

    def get_sidebar_items(self) -> list[dict[str, Any]]:
        """Build sidebar items for mine/functional-medicine with subGroup tags."""
        catalog = self.ensure_catalog_loaded()
        groups = catalog.get("groups") or {}
        items: list[dict[str, Any]] = []
        for g in GROUP_DEFINITIONS:
            gid = g["id"]
            for p in groups.get(gid) or []:
                pmcid = p["pmcid"]
                zh_cache = self._read_json(self.papers_dir / f"{pmcid}.zh.json")
                zh_title = str(zh_cache.get("zhTitle") or "").strip()
                xml_exists = (self.papers_dir / f"{pmcid}.xml").is_file()
                display_name = zh_title if zh_title else p["title"]
                if len(display_name) > 46:
                    display_name = display_name[:45].rstrip() + "…"
                meta_parts = [p.get("journal") or "", p.get("pubDate") or ""]
                if xml_exists:
                    meta_parts.append("已下载")
                items.append({
                    "id": pmcid,
                    "code": pmcid,
                    "name": display_name,
                    "subGroup": gid,
                    "meta": " · ".join(x for x in meta_parts if x),
                    "value": f"引用 {p.get('citedByCount', 0)}",
                    "changePct": None,
                    "subRight": "NEW" if p.get("isNew") else ("已译" if zh_cache else "OA原文"),
                    "searchText": f"{p['title']} {zh_title} {p.get('journal', '')} {pmcid}",
                })
        return items

    def _find_paper_meta(self, pmcid: str) -> dict[str, Any] | None:
        catalog = self.ensure_catalog_loaded()
        target = pmcid.strip().upper()
        for gid, papers in (catalog.get("groups") or {}).items():
            for p in papers:
                if str(p.get("pmcid") or "").upper() == target:
                    return {**p, "subGroup": gid}
        return None

    def ensure_paper_downloaded(self, paper_meta: dict[str, Any]) -> dict[str, Any]:
        """Automatically download Open Access JATS XML into ./papers/{pmcid}.xml and parse sections."""
        pmcid = paper_meta["pmcid"].strip().upper()
        xml_path = self.papers_dir / f"{pmcid}.xml"
        parsed_path = self.papers_dir / f"{pmcid}.parsed.json"

        parsed = self._read_json(parsed_path)
        if parsed and xml_path.is_file() and parsed.get("sections"):
            parsed["localXmlPath"] = str(xml_path)
            parsed["downloaded"] = True
            return parsed

        xml_text = ""
        if xml_path.is_file():
            try:
                xml_text = xml_path.read_text(encoding="utf-8")
            except OSError:
                xml_text = ""
        elif self.allow_network:
            try:
                xml_text = fetch_pmc_fulltext_xml(pmcid)
                xml_path.write_text(xml_text, encoding="utf-8")
            except Exception:
                xml_text = ""

        if xml_text:
            try:
                body_data = _parse_jats_xml(xml_text)
            except Exception:
                body_data = {"title": paper_meta["title"], "abstractParagraphs": [], "sections": []}
        else:
            body_data = {"title": paper_meta["title"], "abstractParagraphs": [], "sections": []}

        abstract_paras = body_data.get("abstractParagraphs") or []
        if not abstract_paras and paper_meta.get("abstract"):
            abstract_paras = [paper_meta["abstract"]]

        parsed_obj = {
            "pmcid": pmcid,
            "title": body_data.get("title") or paper_meta["title"],
            "abstractParagraphs": abstract_paras,
            "sections": body_data.get("sections") or [],
            "downloaded": xml_path.is_file(),
            "localXmlPath": str(xml_path),
            "downloadedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        if parsed_obj["downloaded"] or parsed_obj["sections"]:
            self._write_json(parsed_path, parsed_obj)
        return parsed_obj

    def get_paper_detail(self, pmcid: str) -> dict[str, Any]:
        """Return full split-pane payload for a functional medicine paper."""
        meta = self._find_paper_meta(pmcid)
        if not meta:
            raise KeyError(f"未找到论文：{pmcid}")

        downloaded = self.ensure_paper_downloaded(meta)
        zh_path = self.papers_dir / f"{meta['pmcid']}.zh.json"
        zh_cache = self._read_json(zh_path)

        abstract_text = "\n\n".join(downloaded.get("abstractParagraphs") or []) or meta.get("abstract") or ""
        is_chinese = _detect_is_chinese(meta.get("language", ""), meta["title"], abstract_text)
        group_id = meta.get("subGroup", "adult")
        group_label = GROUP_LABEL_MAP.get(group_id, "功能医学")
        catalog = self.ensure_catalog_loaded()

        europepmc_url = f"https://europepmc.org/article/PMC/{meta['pmcid']}"
        pmc_url = f"https://pmc.ncbi.nlm.nih.gov/articles/{meta['pmcid']}/"
        doi_url = f"https://doi.org/{meta['doi']}" if meta.get("doi") else ""

        return {
            "domain": "mine",
            "domainLabel": "我的",
            "category": "functional-medicine",
            "categoryLabel": f"功能医学 / {group_label}",
            "id": meta["pmcid"],
            "code": meta["pmcid"],
            "title": zh_cache.get("zhTitle") or meta["title"],
            "subtitle": f"{meta.get('journal', '')} · 发表 {meta.get('pubDate', '')} · 被引用 {meta.get('citedByCount', 0)} 次 · {catalog.get('windowMode', '')}",
            "dataSourceNote": f"官方开放获取源：Europe PMC / NCBI PubMed Central（{meta['pmcid']}）· 本地存档：{downloaded['localXmlPath']}",
            "range": "ALL",
            "supportsRange": False,
            "isPaperDetail": True,
            "kpis": [
                {"label": "所属领域", "value": f"功能医学 · {group_label}", "tone": "neutral"},
                {"label": "权威期刊", "value": meta.get("journal") or "--", "tone": "neutral"},
                {"label": "发表日期", "value": meta.get("pubDate") or "--", "tone": "neutral"},
                {"label": "学术引用", "value": f"{meta.get('citedByCount', 0)} 次", "tone": "up" if meta.get("citedByCount", 0) >= 30 else "neutral"},
                {
                    "label": "本地原文存档",
                    "value": "已自动下载" if downloaded.get("downloaded") else "摘要预览",
                    "tone": "up" if downloaded.get("downloaded") else "neutral",
                },
            ],
            "paper": {
                "pmcid": meta["pmcid"],
                "pmid": meta.get("pmid", ""),
                "doi": meta.get("doi", ""),
                "subGroup": group_id,
                "subGroupLabel": group_label,
                "originalTitle": downloaded.get("title") or meta["title"],
                "authors": meta.get("authors", ""),
                "journal": meta.get("journal", ""),
                "pubDate": meta.get("pubDate", ""),
                "citedByCount": meta.get("citedByCount", 0),
                "language": meta.get("language", "eng"),
                "isChinese": is_chinese,
                "downloaded": bool(downloaded.get("downloaded")),
                "localXmlPath": downloaded.get("localXmlPath", ""),
                "europepmcUrl": europepmc_url,
                "pmcUrl": pmc_url,
                "doiUrl": doi_url,
                "abstractParagraphs": downloaded.get("abstractParagraphs") or ([abstract_text] if abstract_text else []),
                "sections": downloaded.get("sections") or [],
                "translationReady": bool(zh_cache),
                "zhTitle": zh_cache.get("zhTitle", ""),
                "zhAbstract": zh_cache.get("zhAbstract", ""),
                "zhSections": zh_cache.get("zhSections") or [],
                "aiInterpretation": zh_cache.get("aiInterpretation", ""),
                "translationSkipped": bool(zh_cache.get("translationSkipped", is_chinese)),
                "translatedAt": zh_cache.get("translatedAt", ""),
                "model": zh_cache.get("model", ""),
                "mediaCopy": self.media.get_cached_media_copy(meta["pmcid"]),
                "videoStatus": self.media.get_video_status(meta["pmcid"]),
            },
            "summary": abstract_text[:600],
            "highlights": [
                f"领域分组：功能医学 / {group_label}",
                f"发表期刊：{meta.get('journal', '')}（{meta.get('pubDate', '')}，被引用 {meta.get('citedByCount', 0)} 次）",
                f"原文存档：{downloaded.get('localXmlPath', '')}",
            ],
            "table": {"columns": [], "rows": []},
        }

    def translate_and_interpret(
        self,
        pmcid: str,
        llm_config: LlmConfig,
        force: bool = False,
    ) -> dict[str, Any]:
        """Translate non-Chinese paper to Chinese (skip if already Chinese) and produce AI functional medicine interpretation."""
        meta = self._find_paper_meta(pmcid)
        if not meta:
            raise KeyError(f"未找到论文：{pmcid}")

        with self._get_paper_lock(meta["pmcid"]):
            zh_path = self.papers_dir / f"{meta['pmcid']}.zh.json"
            cached = self._read_json(zh_path)
            if not force and cached and cached.get("aiInterpretation"):
                return cached
            if not llm_config.configured and cached and cached.get("aiInterpretation"):
                return {**cached, "fromCache": True}

            return self._translate_and_interpret_unlocked(meta, zh_path, llm_config)

    def _translate_and_interpret_unlocked(
        self,
        meta: dict[str, Any],
        zh_path: Path,
        llm_config: LlmConfig,
    ) -> dict[str, Any]:

        downloaded = self.ensure_paper_downloaded(meta)
        abstract_text = "\n\n".join(downloaded.get("abstractParagraphs") or []) or meta.get("abstract") or ""
        is_chinese = _detect_is_chinese(meta.get("language", ""), meta["title"], abstract_text)
        group_label = GROUP_LABEL_MAP.get(meta.get("subGroup", "adult"), "功能医学")

        # Build bounded full-text excerpt for the LLM (title + full abstract + core sections up to ~11,000 chars)
        sec_blocks: list[str] = []
        budget = 9500
        for sec in (downloaded.get("sections") or [])[:8]:
            heading = sec.get("heading") or "Section"
            body = "\n".join((sec.get("paragraphs") or [])[:5])
            chunk = f"## {heading}\n{body}"
            if len(chunk) > budget:
                chunk = chunk[:budget]
            if chunk.strip():
                sec_blocks.append(chunk)
                budget -= len(chunk)
            if budget <= 400:
                break

        paper_prompt = (
            f"目标人群分类：功能医学 - {group_label}\n"
            f"期刊：{meta.get('journal', '')} | 发表日期：{meta.get('pubDate', '')} | 被引用：{meta.get('citedByCount', 0)} 次\n"
            f"原标题：{downloaded.get('title') or meta['title']}\n\n"
            f"【摘要 Abstract】\n{abstract_text}\n\n"
            f"【正文核心章节】\n" + ("\n\n".join(sec_blocks) if sec_blocks else "（仅提供摘要）")
        )

        if is_chinese:
            res = call_chat_completions(
                [
                    {"role": "system", "content": PAPER_INTERPRET_ZH_SYSTEM_PROMPT},
                    {"role": "user", "content": paper_prompt},
                ],
                llm_config,
                timeout_s=90.0,
            )
            result = {
                "pmcid": meta["pmcid"],
                "isChinese": True,
                "translationSkipped": True,
                "zhTitle": meta["title"],
                "zhAbstract": "",
                "zhSections": [],
                "aiInterpretation": res["content"],
                "model": res["model"],
                "translatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        else:
            res = call_chat_completions(
                [
                    {"role": "system", "content": PAPER_TRANSLATE_SYSTEM_PROMPT},
                    {"role": "user", "content": paper_prompt},
                ],
                llm_config,
                timeout_s=110.0,
            )
            parsed_llm = _extract_json_object(res["content"])
            if parsed_llm:
                zh_sections = parsed_llm.get("zhSections")
                if not isinstance(zh_sections, list):
                    zh_sections = []
                result = {
                    "pmcid": meta["pmcid"],
                    "isChinese": False,
                    "translationSkipped": False,
                    "zhTitle": str(parsed_llm.get("zhTitle") or meta["title"]).strip(),
                    "zhAbstract": str(parsed_llm.get("zhAbstract") or "").strip(),
                    "zhSections": [
                        {
                            "heading": str(s.get("heading") or "").strip(),
                            "content": str(s.get("content") or "").strip(),
                        }
                        for s in zh_sections
                        if isinstance(s, dict) and (s.get("heading") or s.get("content"))
                    ],
                    "aiInterpretation": str(parsed_llm.get("aiInterpretation") or "").strip(),
                    "model": res["model"],
                    "translatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
                }
            else:
                result = {
                    "pmcid": meta["pmcid"],
                    "isChinese": False,
                    "translationSkipped": False,
                    "zhTitle": meta["title"],
                    "zhAbstract": "",
                    "zhSections": [],
                    "aiInterpretation": res["content"],
                    "model": res["model"],
                    "translatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
                }

        if not self._find_paper_meta(meta["pmcid"]):
            return result
        self._write_json(zh_path, result)
        return result

    def delete_and_replenish_paper(
        self,
        pmcid: str,
        llm_config: LlmConfig | None = None,
    ) -> dict[str, Any]:
        """Delete a paper from catalog & local cache, record it as dismissed, and prepend latest journal paper(s)."""
        target = pmcid.strip().upper()
        if not target:
            raise KeyError("缺少论文 ID")

        group_id: str | None = None
        with self._lock:
            self.ensure_catalog_loaded()
            groups = self._catalog.get("groups") or {}
            for gid, papers in groups.items():
                if any(str(p.get("pmcid") or "").upper() == target for p in papers):
                    group_id = gid
                    groups[gid] = [p for p in papers if str(p.get("pmcid") or "").upper() != target]
                    break
            if group_id is None:
                raise KeyError(f"未找到论文：{pmcid}")

            dismissed = {
                str(x).strip().upper()
                for x in (self._catalog.get("dismissedIds") or [])
                if str(x).strip()
            }
            dismissed.add(target)
            self._catalog["dismissedIds"] = sorted(dismissed)

            for suffix in (".xml", ".parsed.json", ".zh.json", ".media.json", ".mp4"):
                try:
                    (self.papers_dir / f"{target}{suffix}").unlink(missing_ok=True)
                except OSError:
                    pass

            self._write_json(self.index_path, self._catalog)

        added_papers: list[dict[str, Any]] = []
        if self.allow_network and group_id:
            today_iso = date.today().isoformat()
            candidates: list[dict[str, Any]] = []
            for days_back in (365, 730):
                start_iso = (date.today() - timedelta(days=days_back)).isoformat()
                try:
                    candidates = fetch_europepmc_papers(
                        group_id,
                        start_iso,
                        today_iso,
                        page_size=30,
                        sort="P_PDATE_D desc",
                    )
                except Exception:
                    candidates = []
                if candidates:
                    with self._lock:
                        cur_list = (self._catalog.get("groups") or {}).get(group_id) or []
                        cur_ids = {str(p.get("pmcid") or "").upper() for p in cur_list}
                        dismissed_now = {
                            str(x).strip().upper()
                            for x in (self._catalog.get("dismissedIds") or [])
                            if str(x).strip()
                        }
                        fresh = [
                            {**p, "isNew": True}
                            for p in candidates
                            if str(p.get("pmcid") or "").upper() not in cur_ids
                            and str(p.get("pmcid") or "").upper() not in dismissed_now
                        ]
                        if fresh:
                            picked = fresh[:1]
                            (self._catalog["groups"])[group_id] = picked + cur_list
                            self._catalog["updatedAt"] = time.time()
                            self._catalog["updatedAtStr"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                            self._write_json(self.index_path, self._catalog)
                            added_papers = picked
                            break

        if llm_config and llm_config.configured:
            self.start_background_translations(llm_config)

        return {
            "deleted": target,
            "groupId": group_id,
            "added": [p["pmcid"] for p in added_papers],
            "items": self.get_sidebar_items(),
        }

    def _list_untranslated_pmcids(self) -> list[str]:
        catalog = self.ensure_catalog_loaded()
        groups = catalog.get("groups") or {}
        missing: list[str] = []
        for g in GROUP_DEFINITIONS:
            for p in groups.get(g["id"]) or []:
                pmcid = str(p.get("pmcid") or "").strip().upper()
                if not pmcid:
                    continue
                zh_cache = self._read_json(self.papers_dir / f"{pmcid}.zh.json")
                if not (zh_cache and zh_cache.get("aiInterpretation")):
                    missing.append(pmcid)
        return missing

    def start_background_translations(self, llm_config: LlmConfig) -> dict[str, Any]:
        """Silently translate & interpret all untranslated papers across pregnancy/child/adult in background."""
        missing = self._list_untranslated_pmcids()
        if not missing:
            return {
                "started": False,
                "running": False,
                "total": 0,
                "completed": 0,
                "remaining": 0,
                "newlyTranslated": [],
            }
        if not llm_config.configured:
            return {
                "started": False,
                "running": False,
                "reason": "LLM未配置",
                "total": len(missing),
                "completed": 0,
                "remaining": len(missing),
                "newlyTranslated": [],
            }

        with self._bg_lock:
            if self._bg_thread is not None and self._bg_thread.is_alive():
                st = dict(self._bg_state)
                st["started"] = False
                st["remaining"] = max(0, st["total"] - st["completed"] - st["failed"])
                return st

            self._bg_state = {
                "running": True,
                "total": len(missing),
                "completed": 0,
                "failed": 0,
                "newlyTranslated": [],
            }

            def _worker() -> None:
                def _process_one(pid: str) -> None:
                    try:
                        self.translate_and_interpret(pid, llm_config, force=False)
                        with self._bg_lock:
                            self._bg_state["completed"] += 1
                            self._bg_state["newlyTranslated"].append(pid)
                    except Exception:
                        with self._bg_lock:
                            self._bg_state["failed"] += 1

                try:
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        list(pool.map(_process_one, missing))
                finally:
                    with self._bg_lock:
                        self._bg_state["running"] = False

            self._bg_thread = threading.Thread(target=_worker, name="func-med-bg-translate", daemon=True)
            self._bg_thread.start()
            st = dict(self._bg_state)
            st["started"] = True
            st["remaining"] = len(missing)
            return st

    def get_background_translation_status(self) -> dict[str, Any]:
        with self._bg_lock:
            st = dict(self._bg_state)
            st["remaining"] = max(0, st["total"] - st["completed"] - st["failed"])
            st["newlyTranslated"] = list(st["newlyTranslated"])
            return st
