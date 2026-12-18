"""Functional Medicine Self-Media Copywriting & 5-Minute Science Video Export Service.

Generates:
1. High-retention, scientifically rigorous functional medicine popular-science copywriting
   (./papers/{pmcid}.media.json) that synthesizes the paper's findings with broader
   functional medicine & nutritional biochemistry principles.
2. A cohesive ~5-minute 1280x720 HD MP4科普视频 (./papers/{pmcid}.mp4) with:
   - Unified visual design system across all scenes (consistent palette, header, layout,
     typography, progress bar, and synchronized subtitles — zero jarring style shifts).
   - Natural Chinese neural voiceover via edge-tts (with Windows SAPI fallback).
   - FFmpeg H.264/AAC fast-start encoding for smooth in-browser playback and direct export.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from llm_client import LlmConfig, call_chat_completions

VIDEO_WIDTH = 1280
VIDEO_HEIGHT = 720
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"

# Unified Clinical-Editorial Visual System (strictly consistent across every frame)
PALETTE = {
    "bg": (246, 249, 247),           # Warm alabaster-sage canvas
    "header_bg": (16, 69, 54),       # Deep forest moss header
    "header_accent": (217, 154, 30), # Warm amber accent line
    "card_bg": (255, 255, 255),      # Crisp white content card
    "card_border": (214, 226, 220),  # Soft sage border
    "panel_tint": (237, 245, 241),   # Light moss tint box
    "amber_tint": (253, 246, 232),   # Soft amber highlight box
    "alert_tint": (253, 239, 238),   # Soft coral myth box
    "primary": (23, 107, 85),        # Brand moss green
    "primary_dark": (15, 68, 54),    # Deep ink green
    "accent": (212, 136, 42),        # Warm gold/amber
    "coral": (195, 70, 61),          # Controlled coral for myths/warnings
    "ink": (23, 35, 33),             # Primary text
    "muted": (92, 108, 102),         # Secondary text
    "sub_bg": (15, 31, 27),          # Subtitle bar dark backdrop
    "sub_text": (248, 250, 249),     # High-contrast subtitle text
    "white": (255, 255, 255),
}

MEDIA_COPY_SYSTEM_PROMPT = "\n".join([
    "你是拥有多年临床一线经验的**资深注册营养师**，兼具深厚的功能医学系统思维与分子营养学功底，同时也是头部健康科普自媒体主编（擅长公众号长文、B站/视频号/抖音5分钟深度科普视频脚本）。",
    "你的任务是基于用户提供的权威英文/中文功能医学论文，创作一套【科学严谨、重点突出、旁征博引、抓人眼球、高完播高传播】的自媒体科普文案，并配套输出约 5 分钟（280~330 秒）的 8 分镜视频脚本。",
    "",
    "创作核心要求：",
    "1. 【资深营养师 + 功能医学旁征博引，不拘泥于单篇论文】：以当前论文的核心发现为锚点，充分发挥你作为资深营养师的深厚功能医学功底（如肠道微生态-免疫-线粒体-内分泌轴、关键营养素协同与生物利用度如维生素D3+K2+镁、Omega-3抗炎消退介质SPM、活性叶酸与甲基化循环、丁酸与肠屏障紧密连接，以及真实日常膳食餐盘搭配、食材选择与补剂避坑），把底层机制讲透、把日常饮食与生活方式建议落到实处。",
    "2. 【科学严谨、拒绝伪科学】：所有机制与营养素延伸必须符合循证医学与营养生物化学共识；严禁编造当前论文里不存在的具体实验数字；涉及人群干预必须明确安全边界与“临床决策请遵医嘱”。",
    "3. 【强传播力与可读性】：开头 15 秒必须用大众痛点/反常识认知牢牢抓住目标人群眼球；全文深入浅出、金句频出、层次分明。",
    "4. 【严格控制 5 分钟口播字数】：中文严谨科普正常语速约 220~240 字/分钟，8 个分镜的 narration（口播逐字稿）总字数请控制在 **1150~1350 字** 之间（每镜约 140~175 字），确保合成语音后总时长恰好在 **4分40秒 ~ 5分30秒** 左右。",
    "5. 【前后视觉风格高度一致】：每个分镜的 headline（≤16字）、keyPoints（3条，每条≤24字）与 diagramItems（3~4个短词节点）用于在同一套严谨科普信息图模板中渲染。",
    "",
    "请严格输出一个合法的纯 JSON 对象（不要用 ```json 包裹），字段如下：",
    '{',
    '  "hookTitle": "string，主推高点击爆款标题（科学不标题党）",',
    '  "altTitles": ["备选标题1（小红书/视频号向）", "备选标题2（B站/知乎深度向）", "备选标题3（痛点提问向）"],',
    '  "targetAudience": "string，精准目标受众画像",',
    '  "tags": ["#功能医学", "#标签2", "#标签3", "#标签4", "#标签5"],',
    '  "fullArticle": "string，完整的 Markdown 自媒体科普长文（约 1300~1800 字，含吸睛导语、研究拆解、功能医学营养素旁征博引、避坑指南、分层落地清单与结语互动，可直接复制发布）",',
    '  "scenes": [',
    '    {',
    '      "index": 1,',
    '      "chapterTag": "01 · 痛点直击",',
    '      "headline": "不超过16字的画面主标题",',
    '      "visualType": "highlight_stat | mechanism_flow | nutrient_synergy | myth_vs_fact | action_checklist | summary_takeaway",',
    '      "keyPoints": ["核心要点1（≤24字）", "核心要点2（≤24字）", "核心要点3（≤24字）"],',
    '      "diagramItems": ["节点或关键词1", "节点或关键词2", "节点或关键词3"],',
    '      "narration": "140~175字的流畅口播逐字稿，自然口语化、有节奏感、与画面要点高度一致",',
    '      "citationNote": "画面底角简短依据标注（如论文期刊或营养学机制）"',
    '    }',
    '  ]',
    '}',
    "注意：scenes 必须恰好包含 8 个分镜，依次覆盖：01痛点钩子、02权威研究核心发现、03底层生物学机制、04功能医学营养素旁征博引、05常见认知误区避坑、06饮食与生活方式落地、07安全边界与个体化提醒、08总结金句与互动引导。",
])


def _extract_json(raw: str) -> dict[str, Any] | None:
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


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\Dengb.ttf",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\msyh.ttc",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\Deng.ttf",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int, max_lines: int = 4) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    lines: list[str] = []
    cur = ""
    for ch in clean:
        test = cur + ch
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    elif cur and len(lines) == max_lines:
        last = lines[-1]
        if len(last) > 2:
            lines[-1] = last[:-1] + "…"
    return lines


def _split_sentences(text: str) -> list[str]:
    """Split Chinese narration into natural subtitle chunks (18~36 chars each)."""
    raw = re.sub(r"\s+", "", (text or "").strip())
    if not raw:
        return []
    parts = re.split(r"(?<=[。！？；!?])", raw)
    chunks: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(part) <= 36:
            chunks.append(part)
        else:
            subparts = re.split(r"(?<=[，,、：:])", part)
            buf = ""
            for sp in subparts:
                if len(buf) + len(sp) <= 34:
                    buf += sp
                else:
                    if buf:
                        chunks.append(buf)
                    buf = sp
            if buf:
                chunks.append(buf)
    # Merge tiny trailing fragments (< 6 chars) into previous chunk
    merged: list[str] = []
    for c in chunks:
        if merged and len(c) < 6 and len(merged[-1]) + len(c) <= 40:
            merged[-1] += c
        else:
            merged.append(c)
    return merged or [raw[:36]]


def _get_ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError("未找到 FFmpeg，请安装 imageio-ffmpeg 或系统 ffmpeg。") from exc


def _probe_audio_duration(ffmpeg_exe: str, audio_path: Path) -> float:
    """Measure exact audio duration in seconds via ffmpeg stderr output."""
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(audio_path), "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    m = re.search(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m2 = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if m2:
        return int(m2.group(1)) * 3600 + int(m2.group(2)) * 60 + float(m2.group(3))
    return 6.0


def _synthesize_tts_audio(text: str, out_path: Path, voice: str = DEFAULT_VOICE) -> Path:
    """Synthesize Chinese speech using edge-tts, with Windows SAPI PowerShell fallback."""
    clean_text = re.sub(r"[#*_`>]", "", text or "").strip()
    if not clean_text:
        clean_text = "功能医学严谨科普。"

    # 1) Primary: Microsoft Edge Neural TTS
    try:
        import edge_tts  # type: ignore

        async def _run() -> None:
            comm = edge_tts.Communicate(clean_text, voice=voice, rate="+0%")
            await comm.save(str(out_path))

        asyncio.run(_run())
        if out_path.is_file() and out_path.stat().st_size > 1000:
            return out_path
    except Exception:
        pass

    # 2) Fallback: Windows SAPI SpeechSynthesizer -> WAV
    wav_path = out_path.with_suffix(".wav")
    escaped = clean_text.replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{str(wav_path)}'); "
        f"$s.Speak('{escaped}'); "
        "$s.Dispose();"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True, timeout=60)
    if wav_path.is_file() and wav_path.stat().st_size > 1000:
        return wav_path
    raise RuntimeError("语音合成失败（edge-tts 与系统语音均不可用）。")


def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    radius: int,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] | None = None,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def _draw_common_chrome(
    draw: ImageDraw.ImageDraw,
    group_label: str,
    journal: str,
    pmcid: str,
    scene_idx: int,
    total_scenes: int,
    progress_ratio: float,
    citation_note: str,
) -> None:
    """Render the unified header, step indicator, and footer progress bar shared by every frame."""
    # Top header bar
    draw.rectangle((0, 0, VIDEO_WIDTH, 76), fill=PALETTE["header_bg"])
    draw.rectangle((0, 76, VIDEO_WIDTH, 81), fill=PALETTE["header_accent"])

    f_brand = _get_font(22, bold=True)
    f_meta = _get_font(16, bold=False)
    f_small = _get_font(14, bold=False)

    # Series pill
    _draw_rounded_rect(draw, (42, 20, 290, 56), radius=18, fill=(28, 97, 78))
    draw.text((60, 26), f"功能医学严谨科普 · {group_label}", font=f_brand if len(group_label) <= 2 else _get_font(19, bold=True), fill=PALETTE["white"])

    # Paper source info on header right
    src_txt = f"{journal[:32]} · {pmcid}" if journal else pmcid
    bbox = draw.textbbox((0, 0), src_txt, font=f_meta)
    draw.text((VIDEO_WIDTH - 42 - (bbox[2] - bbox[0]), 28), src_txt, font=f_meta, fill=(214, 232, 224))

    # Chapter progress dots in header center
    if total_scenes > 0:
        dot_gap = 26
        total_w = (total_scenes - 1) * dot_gap
        start_x = (VIDEO_WIDTH - total_w) // 2 + 40
        cy = 38
        for i in range(1, total_scenes + 1):
            cx = start_x + (i - 1) * dot_gap
            if i == scene_idx:
                draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=PALETTE["header_accent"])
            elif i < scene_idx:
                draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(134, 204, 178))
            else:
                draw.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(52, 108, 92))

    # Citation corner above subtitle bar
    if citation_note:
        cit = f"参考依据：{citation_note[:56]}"
        draw.text((48, VIDEO_HEIGHT - 122), cit, font=f_small, fill=PALETTE["muted"])

    # Bottom subtitle bar & unified timeline progress
    draw.rectangle((0, VIDEO_HEIGHT - 94, VIDEO_WIDTH, VIDEO_HEIGHT), fill=PALETTE["sub_bg"])
    draw.rectangle((0, VIDEO_HEIGHT - 6, VIDEO_WIDTH, VIDEO_HEIGHT), fill=(36, 56, 50))
    fill_w = int(VIDEO_WIDTH * max(0.0, min(1.0, progress_ratio)))
    if fill_w > 0:
        draw.rectangle((0, VIDEO_HEIGHT - 6, fill_w, VIDEO_HEIGHT), fill=PALETTE["header_accent"])


def _draw_subtitle(draw: ImageDraw.ImageDraw, subtitle: str) -> None:
    if not subtitle:
        return
    f_sub = _get_font(26, bold=True)
    lines = _wrap_text(draw, subtitle, f_sub, VIDEO_WIDTH - 120, max_lines=2)
    total_h = len(lines) * 34
    start_y = VIDEO_HEIGHT - 94 + (88 - total_h) // 2
    for idx, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=f_sub)
        lw = bbox[2] - bbox[0]
        x = (VIDEO_WIDTH - lw) // 2
        draw.text((x, start_y + idx * 34), line, font=f_sub, fill=PALETTE["sub_text"])


def _render_intro_outro_frame(
    is_intro: bool,
    title: str,
    subtitle_line: str,
    group_label: str,
    journal: str,
    pmcid: str,
    tags: list[str],
) -> Image.Image:
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), PALETTE["header_bg"])
    draw = ImageDraw.Draw(img)

    # Subtle geometric clinical accents (consistent with body palette)
    draw.rectangle((0, 0, VIDEO_WIDTH, 10), fill=PALETTE["header_accent"])
    draw.rectangle((0, VIDEO_HEIGHT - 10, VIDEO_WIDTH, VIDEO_HEIGHT), fill=PALETTE["header_accent"])
    _draw_rounded_rect(draw, (72, 68, VIDEO_WIDTH - 72, VIDEO_HEIGHT - 68), radius=20, fill=(22, 82, 65), outline=(66, 134, 113), width=2)

    f_badge = _get_font(22, bold=True)
    f_title = _get_font(44, bold=True)
    f_sub = _get_font(24, bold=False)
    f_tag = _get_font(18, bold=False)

    badge_txt = f"功能医学严谨科普 · {group_label}专题" if is_intro else "严谨医学提示 · 关注收藏不迷路"
    _draw_rounded_rect(draw, (118, 118, 490, 164), radius=23, fill=PALETTE["header_accent"])
    draw.text((142, 126), badge_txt, font=f_badge, fill=PALETTE["primary_dark"])

    t_lines = _wrap_text(draw, title, f_title, VIDEO_WIDTH - 240, max_lines=3)
    y = 205
    for line in t_lines:
        draw.text((118, y), line, font=f_title, fill=PALETTE["white"])
        y += 62

    s_lines = _wrap_text(draw, subtitle_line, f_sub, VIDEO_WIDTH - 240, max_lines=3)
    y += 18
    for line in s_lines:
        draw.text((118, y), line, font=f_sub, fill=(212, 232, 224))
        y += 38

    meta_str = f"文献锚点：{journal} ({pmcid})  |  " + "  ".join(tags[:4])
    draw.text((118, VIDEO_HEIGHT - 132), meta_str[:76], font=f_tag, fill=(176, 208, 196))
    return img


def _render_scene_frame(
    scene: dict[str, Any],
    total_scenes: int,
    group_label: str,
    journal: str,
    pmcid: str,
    subtitle: str,
    progress_ratio: float,
) -> Image.Image:
    """Render one HD frame using the unified clinical-editorial template."""
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), PALETTE["bg"])
    draw = ImageDraw.Draw(img)

    scene_idx = int(scene.get("index") or 1)
    chapter_tag = str(scene.get("chapterTag") or f"{scene_idx:02d} · 核心解读")
    headline = str(scene.get("headline") or "")
    vtype = str(scene.get("visualType") or "mechanism_flow")
    key_points = [str(x) for x in (scene.get("keyPoints") or [])[:3]]
    diagram_items = [str(x) for x in (scene.get("diagramItems") or [])[:4]]
    citation = str(scene.get("citationNote") or journal or pmcid)

    _draw_common_chrome(draw, group_label, journal, pmcid, scene_idx, total_scenes, progress_ratio, citation)

    f_tag = _get_font(18, bold=True)
    f_head = _get_font(36, bold=True)
    f_pt_num = _get_font(20, bold=True)
    f_pt = _get_font(23, bold=False)
    f_diag_title = _get_font(20, bold=True)
    f_diag_item = _get_font(20, bold=True)

    # Chapter tag pill & Headline
    tag_bbox = draw.textbbox((0, 0), chapter_tag, font=f_tag)
    tag_w = max(140, (tag_bbox[2] - tag_bbox[0]) + 36)
    _draw_rounded_rect(draw, (48, 102, 48 + tag_w, 138), radius=18, fill=PALETTE["panel_tint"], outline=PALETTE["primary"], width=1)
    draw.text((66, 108), chapter_tag, font=f_tag, fill=PALETTE["primary"])

    h_lines = _wrap_text(draw, headline, f_head, VIDEO_WIDTH - 100, max_lines=1)
    if h_lines:
        draw.text((48, 152), h_lines[0], font=f_head, fill=PALETTE["ink"])

    # Main 2-column content area: Left = 3 Key Points Card, Right = Structured Diagram Card
    left_box = (48, 214, 710, 578)
    right_box = (734, 214, 1232, 578)
    _draw_rounded_rect(draw, left_box, radius=14, fill=PALETTE["card_bg"], outline=PALETTE["card_border"], width=2)
    _draw_rounded_rect(draw, right_box, radius=14, fill=PALETTE["card_bg"], outline=PALETTE["card_border"], width=2)

    # Left Card: Core Takeaways
    draw.text((74, 234), "核心要点拆解", font=f_diag_title, fill=PALETTE["primary"])
    draw.line((74, 268, 684, 268), fill=PALETTE["card_border"], width=1)

    py_cursor = 286
    for idx, pt in enumerate(key_points, 1):
        _draw_rounded_rect(draw, (74, py_cursor + 2, 108, py_cursor + 36), radius=8, fill=PALETTE["primary"])
        draw.text((85, py_cursor + 5), str(idx), font=f_pt_num, fill=PALETTE["white"])
        p_lines = _wrap_text(draw, pt, f_pt, 558, max_lines=2)
        for li, pl in enumerate(p_lines):
            draw.text((124, py_cursor + li * 32), pl, font=f_pt, fill=PALETTE["ink"])
        py_cursor += 92

    # Right Card: Content-Matched Infographic in the SAME Visual System
    diag_titles = {
        "highlight_stat": "关键临床洞察",
        "mechanism_flow": "功能医学机制链条",
        "nutrient_synergy": "营养素协同网络",
        "myth_vs_fact": "常见误区 vs 科学正解",
        "action_checklist": "日常落地行动清单",
        "summary_takeaway": "核心记忆锚点",
    }
    draw.text((760, 234), diag_titles.get(vtype, "结构化图解"), font=f_diag_title, fill=PALETTE["primary"])
    draw.line((760, 268, 1206, 268), fill=PALETTE["card_border"], width=1)

    items = diagram_items if diagram_items else key_points[:3]
    if vtype == "myth_vs_fact" and len(items) >= 2:
        # 2-row comparison: top coral myth, bottom moss fact
        _draw_rounded_rect(draw, (760, 290, 1206, 412), radius=12, fill=PALETTE["alert_tint"], outline=PALETTE["coral"], width=2)
        draw.text((780, 304), "✕ 常见误区", font=f_tag, fill=PALETTE["coral"])
        for li, line in enumerate(_wrap_text(draw, items[0], f_diag_item, 404, max_lines=2)):
            draw.text((780, 336 + li * 30), line, font=f_diag_item, fill=PALETTE["ink"])

        _draw_rounded_rect(draw, (760, 434, 1206, 556), radius=12, fill=PALETTE["panel_tint"], outline=PALETTE["primary"], width=2)
        draw.text((780, 448), "✓ 功能医学正解", font=f_tag, fill=PALETTE["primary"])
        for li, line in enumerate(_wrap_text(draw, items[1], f_diag_item, 404, max_lines=2)):
            draw.text((780, 480 + li * 30), line, font=f_diag_item, fill=PALETTE["ink"])
    else:
        # Unified vertical flow / synergy / checklist boxes (3-4 nodes)
        count = min(4, max(1, len(items)))
        box_h = 60 if count == 4 else 72
        gap = 14 if count == 4 else 22
        y0 = 288
        for idx, item in enumerate(items[:count]):
            y1 = y0 + box_h
            bg = PALETTE["amber_tint"] if (vtype == "nutrient_synergy" and idx == 0) else PALETTE["panel_tint"]
            border = PALETTE["accent"] if (vtype == "nutrient_synergy" and idx == 0) else PALETTE["primary"]
            _draw_rounded_rect(draw, (760, y0, 1206, y1), radius=10, fill=bg, outline=border, width=2)
            prefix = f"STEP {idx + 1}  " if vtype == "mechanism_flow" else (f"✓ " if vtype == "action_checklist" else "● ")
            lines = _wrap_text(draw, prefix + item, f_diag_item, 414, max_lines=2)
            ty = y0 + (box_h - len(lines) * 26) // 2
            for li, ln in enumerate(lines):
                draw.text((778, ty + li * 26), ln, font=f_diag_item, fill=PALETTE["ink"])
            # Connecting arrow for mechanism flow
            if vtype == "mechanism_flow" and idx < count - 1:
                ax = 983
                draw.line((ax, y1 + 2, ax, y1 + gap - 4), fill=PALETTE["primary"], width=3)
                draw.polygon([(ax - 6, y1 + gap - 8), (ax + 6, y1 + gap - 8), (ax, y1 + gap - 1)], fill=PALETTE["primary"])
            y0 = y1 + gap

    _draw_subtitle(draw, subtitle)
    return img


class PaperMediaService:
    """Manages self-media copywriting cache and async 5-minute HD video export."""

    def __init__(self, papers_dir: Path) -> None:
        self.papers_dir = papers_dir
        self._lock = threading.Lock()
        self._video_jobs: dict[str, dict[str, Any]] = {}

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

    def get_cached_media_copy(self, pmcid: str) -> dict[str, Any] | None:
        pid = pmcid.strip().upper()
        data = self._read_json(self.papers_dir / f"{pid}.media.json")
        return data if data.get("fullArticle") and data.get("scenes") else None

    def get_video_status(self, pmcid: str) -> dict[str, Any]:
        pid = pmcid.strip().upper()
        mp4_path = self.papers_dir / f"{pid}.mp4"
        with self._lock:
            job = dict(self._video_jobs.get(pid) or {})
        if job.get("running"):
            return job
        if mp4_path.is_file() and mp4_path.stat().st_size > 10000:
            meta = self._read_json(self.papers_dir / f"{pid}.media.json")
            return {
                "pmcid": pid,
                "running": False,
                "ready": True,
                "progressPct": 100,
                "stage": "视频已就绪，可在线播放或导出 MP4",
                "durationSec": job.get("durationSec") or meta.get("videoDurationSec") or 0,
                "fileSizeMb": round(mp4_path.stat().st_size / (1024 * 1024), 2),
                "videoUrl": f"/api/papers/video/file?id={pid}",
                "downloadUrl": f"/api/papers/video/file?id={pid}&download=1",
                "generatedAt": job.get("generatedAt") or meta.get("videoGeneratedAt") or "",
            }
        if job.get("error"):
            return job
        return {
            "pmcid": pid,
            "running": False,
            "ready": False,
            "progressPct": 0,
            "stage": "尚未生成科普视频",
        }

    def generate_media_copy(
        self,
        paper_detail: dict[str, Any],
        llm_config: LlmConfig,
        force: bool = False,
    ) -> dict[str, Any]:
        """Generate (or return cached) self-media copywriting & 8-scene 5-minute video script."""
        p = paper_detail["paper"]
        pid = p["pmcid"].strip().upper()
        media_path = self.papers_dir / f"{pid}.media.json"

        cached = self.get_cached_media_copy(pid)
        if not force and cached:
            return cached
        if not llm_config.configured and cached:
            return {**cached, "fromCache": True}

        abstract_txt = "\n".join(p.get("abstractParagraphs") or [])
        sec_chunks: list[str] = []
        budget = 6500
        for sec in (p.get("sections") or [])[:6]:
            chunk = f"## {sec.get('heading', '')}\n" + "\n".join((sec.get("paragraphs") or [])[:4])
            if len(chunk) > budget:
                chunk = chunk[:budget]
            if chunk.strip():
                sec_chunks.append(chunk)
                budget -= len(chunk)
            if budget <= 400:
                break

        user_prompt = "\n".join([
            f"目标人群分类：功能医学 - {p.get('subGroupLabel', '成人')}",
            f"权威期刊：{p.get('journal', '')} | 发表日期：{p.get('pubDate', '')} | 被引用：{p.get('citedByCount', 0)} 次 | PMCID：{pid}",
            f"论文原标题：{p.get('originalTitle', '')}",
            f"中文标题：{p.get('zhTitle', '') or p.get('originalTitle', '')}",
            "",
            "【已有 AI 功能医学深度解读】",
            (p.get("aiInterpretation") or "（暂无）")[:2500],
            "",
            "【论文摘要】",
            abstract_txt[:2200],
            "",
            "【正文核心节选】",
            "\n\n".join(sec_chunks) if sec_chunks else "（以摘要与深度解读为准）",
        ])

        res = call_chat_completions(
            [
                {"role": "system", "content": MEDIA_COPY_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            llm_config,
            timeout_s=130.0,
        )

        parsed = _extract_json(res["content"])
        if not parsed or not parsed.get("scenes"):
            raise RuntimeError("大模型返回的自媒体文案结构不完整，请点击重新生成。")

        raw_scenes = parsed.get("scenes") or []
        scenes: list[dict[str, Any]] = []
        total_chars = 0
        for idx, sc in enumerate(raw_scenes[:8], 1):
            if not isinstance(sc, dict):
                continue
            narr = str(sc.get("narration") or "").strip()
            total_chars += len(narr)
            scenes.append({
                "index": idx,
                "chapterTag": str(sc.get("chapterTag") or f"{idx:02d} · 核心要点").strip(),
                "headline": str(sc.get("headline") or "").strip(),
                "visualType": str(sc.get("visualType") or "mechanism_flow").strip(),
                "keyPoints": [str(x).strip() for x in (sc.get("keyPoints") or []) if str(x).strip()][:3],
                "diagramItems": [str(x).strip() for x in (sc.get("diagramItems") or []) if str(x).strip()][:4],
                "narration": narr,
                "citationNote": str(sc.get("citationNote") or p.get("journal") or pid).strip(),
            })

        est_sec = max(60, int(round((total_chars / 3.9) + 8)))  # ~234 chars/min + intro/outro
        result = {
            "pmcid": pid,
            "subGroupLabel": p.get("subGroupLabel", "成人"),
            "journal": p.get("journal", ""),
            "hookTitle": str(parsed.get("hookTitle") or p.get("zhTitle") or p.get("originalTitle") or "").strip(),
            "altTitles": [str(t).strip() for t in (parsed.get("altTitles") or []) if str(t).strip()][:3],
            "targetAudience": str(parsed.get("targetAudience") or f"关注{p.get('subGroupLabel', '功能医学')}健康的人群").strip(),
            "tags": [str(t).strip() for t in (parsed.get("tags") or []) if str(t).strip()][:6],
            "fullArticle": str(parsed.get("fullArticle") or "").strip(),
            "scenes": scenes,
            "narrationChars": total_chars,
            "estimatedDurationSec": est_sec,
            "model": res["model"],
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        self._write_json(media_path, result)
        return result

    def start_video_export(
        self,
        paper_detail: dict[str, Any],
        llm_config: LlmConfig,
        force: bool = False,
        voice: str = DEFAULT_VOICE,
    ) -> dict[str, Any]:
        """Start asynchronous 5-minute HD MP4 rendering job."""
        p = paper_detail["paper"]
        pid = p["pmcid"].strip().upper()
        mp4_path = self.papers_dir / f"{pid}.mp4"

        if not force and mp4_path.is_file() and mp4_path.stat().st_size > 10000:
            return self.get_video_status(pid)

        with self._lock:
            existing = self._video_jobs.get(pid)
            if existing and existing.get("running"):
                return dict(existing)
            self._video_jobs[pid] = {
                "pmcid": pid,
                "running": True,
                "ready": False,
                "progressPct": 5,
                "stage": "准备文案与语音合成引擎…",
                "error": None,
            }

        def _update(pct: int, stage: str, **extra: Any) -> None:
            with self._lock:
                st = self._video_jobs.get(pid, {"pmcid": pid})
                st["progressPct"] = pct
                st["stage"] = stage
                st.update(extra)
                self._video_jobs[pid] = st

        def _worker() -> None:
            try:
                media = self.get_cached_media_copy(pid)
                if not media:
                    _update(10, "正在生成自媒体科普文案与分镜脚本…")
                    media = self.generate_media_copy(paper_detail, llm_config, force=False)
                self._render_video_sync(pid, media, voice, _update)
            except Exception as exc:
                _update(0, f"视频生成失败：{exc}", running=False, ready=False, error=str(exc))

        threading.Thread(target=_worker, name=f"fm-video-{pid}", daemon=True).start()
        return self.get_video_status(pid)

    def _render_video_sync(
        self,
        pmcid: str,
        media: dict[str, Any],
        voice: str,
        on_progress: Any,
    ) -> Path:
        ffmpeg_exe = _get_ffmpeg_exe()
        scenes = media.get("scenes") or []
        if not scenes:
            raise RuntimeError("缺少分镜脚本，请先生成自媒体文案。")

        group_label = media.get("subGroupLabel") or "功能医学"
        journal = media.get("journal") or ""
        tags = media.get("tags") or []
        hook_title = media.get("hookTitle") or pmcid
        out_mp4 = self.papers_dir / f"{pmcid}.mp4"

        with tempfile.TemporaryDirectory(prefix=f"fm_vid_{pmcid}_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)

            # Step 1: Synthesize intro, scene voiceovers, and outro in parallel
            on_progress(18, f"正在合成片头、{len(scenes)} 段正文与片尾中文神经网络配音…")
            intro_text = f"欢迎收看功能医学严谨科普。{hook_title}"
            outro_text = "科学管理健康，从理解身体底层机制开始。本视频仅作健康科普参考，具体诊疗与营养方案请遵医嘱，欢迎点赞收藏。"
            all_tasks: list[tuple[int, str, Path]] = [
                (0, intro_text, tmp_dir / "intro.mp3"),
                *[
                    (i, sc.get("narration") or "", tmp_dir / f"scene_{i:02d}.mp3")
                    for i, sc in enumerate(scenes, 1)
                ],
                (len(scenes) + 1, outro_text, tmp_dir / "outro.mp3"),
            ]

            def _synth(task: tuple[int, str, Path]) -> tuple[int, Path, float]:
                idx, txt, target = task
                actual = _synthesize_tts_audio(txt, target, voice=voice)
                dur = _probe_audio_duration(ffmpeg_exe, actual)
                return idx, actual, max(2.0, dur)

            with ThreadPoolExecutor(max_workers=4) as pool:
                synth_results = list(pool.map(_synth, all_tasks))
            synth_results.sort(key=lambda x: x[0])

            intro_audio_path, intro_dur = synth_results[0][1], synth_results[0][2]
            scene_audio_results = synth_results[1:-1]
            outro_audio_path, outro_dur = synth_results[-1][1], synth_results[-1][2]
            total_dur = intro_dur + sum(d for _, _, d in scene_audio_results) + outro_dur

            # Step 2: Render unified HD frames (Intro + per-subtitle frames + Outro)
            on_progress(45, "正在渲染统一视觉风格的 720p 科普信息图与同步字幕…")
            concat_lines: list[str] = []
            frame_seq = 0
            elapsed = 0.0

            def _add_frame(img: Image.Image, duration: float) -> None:
                nonlocal frame_seq
                frame_seq += 1
                fp = tmp_dir / f"frame_{frame_seq:04d}.png"
                img.save(fp, format="PNG", optimize=False)
                # Escape backslashes for ffmpeg concat demuxer on Windows
                posix = fp.as_posix().replace("'", "'\\''")
                concat_lines.append(f"file '{posix}'")
                concat_lines.append(f"duration {duration:.3f}")

            # Intro card
            intro_img = _render_intro_outro_frame(
                True,
                hook_title,
                f"面向人群：{media.get('targetAudience', group_label)}  ·  严谨循证功能医学解读",
                group_label,
                journal,
                pmcid,
                tags,
            )
            _add_frame(intro_img, intro_dur)
            elapsed += intro_dur

            # Body scenes
            for idx, sc in enumerate(scenes):
                _, _, sc_dur = scene_audio_results[idx]
                subs = _split_sentences(sc.get("narration") or "")
                total_len = sum(len(s) for s in subs) or 1
                for sub in subs:
                    seg_dur = max(0.8, sc_dur * (len(sub) / total_len))
                    prog = (elapsed + seg_dur * 0.5) / total_dur
                    frame_img = _render_scene_frame(
                        sc,
                        len(scenes),
                        group_label,
                        journal,
                        pmcid,
                        sub,
                        prog,
                    )
                    _add_frame(frame_img, seg_dur)
                    elapsed += seg_dur

            # Outro card
            outro_img = _render_intro_outro_frame(
                False,
                "科学管理健康，从理解身体底层机制开始",
                "本视频基于公开同行评审文献与功能医学营养学原理整理，仅作健康科普参考，具体诊疗与补充剂方案请遵医嘱。",
                group_label,
                journal,
                pmcid,
                tags,
            )
            _add_frame(outro_img, outro_dur)
            # Duplicate last file entry per ffmpeg concat demuxer specification
            concat_lines.append(concat_lines[-2])

            video_list_path = tmp_dir / "frames.txt"
            video_list_path.write_text("\n".join(concat_lines), encoding="utf-8")

            # Step 3: Build unified 44.1kHz stereo audio track (universal browser/player compatibility)
            on_progress(68, "正在对齐音画轨道并合成 44.1kHz 立体声配音…")
            ordered_audios: list[Path] = [intro_audio_path] + [ap for _, ap, _ in scene_audio_results] + [outro_audio_path]
            norm_wavs: list[Path] = []
            for idx, ap in enumerate(ordered_audios):
                nw = tmp_dir / f"norm_{idx:02d}.wav"
                subprocess.run(
                    [
                        ffmpeg_exe,
                        "-y",
                        "-i", str(ap),
                        "-af", "volume=1.35",
                        "-ar", "44100",
                        "-ac", "2",
                        "-c:a", "pcm_s16le",
                        str(nw),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                norm_wavs.append(nw)

            audio_list_path = tmp_dir / "audio.txt"
            audio_list_path.write_text(
                "\n".join(f"file '{w.as_posix()}'" for w in norm_wavs),
                encoding="utf-8",
            )
            merged_audio = tmp_dir / "merged_audio.wav"
            subprocess.run(
                [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(audio_list_path), "-c", "copy", str(merged_audio)],
                check=True,
                capture_output=True,
                timeout=60,
            )

            # Step 4: Encode final H.264/AAC MP4 (44.1kHz stereo AAC)
            on_progress(82, "正在编码导出 720p H.264 高清有声 MP4 视频…")
            tmp_mp4 = out_mp4.with_suffix(".tmp.mp4")
            subprocess.run(
                [
                    ffmpeg_exe,
                    "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(video_list_path),
                    "-i", str(merged_audio),
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "23",
                    "-r", "24",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    "-ar", "44100",
                    "-ac", "2",
                    "-movflags", "+faststart",
                    "-shortest",
                    str(tmp_mp4),
                ],
                check=True,
                capture_output=True,
                timeout=240,
            )
            tmp_mp4.replace(out_mp4)

        final_dur = round(total_dur, 1)
        gen_time = datetime.now().strftime("%Y-%m-%d %H:%M")
        # Persist video metadata into .media.json
        media_path = self.papers_dir / f"{pmcid}.media.json"
        saved_meta = self._read_json(media_path)
        if saved_meta:
            saved_meta["videoDurationSec"] = final_dur
            saved_meta["videoGeneratedAt"] = gen_time
            self._write_json(media_path, saved_meta)

        on_progress(
            100,
            "视频已就绪，可在线播放或导出 MP4",
            running=False,
            ready=True,
            durationSec=final_dur,
            fileSizeMb=round(out_mp4.stat().st_size / (1024 * 1024), 2),
            videoUrl=f"/api/papers/video/file?id={pmcid}",
            downloadUrl=f"/api/papers/video/file?id={pmcid}&download=1",
            generatedAt=gen_time,
            error=None,
        )
        return out_mp4
