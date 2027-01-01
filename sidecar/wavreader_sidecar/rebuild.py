import hashlib
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import fitz

from .paper import TextBlock

MARKER_COLOR = (0.85, 0.42, 0.1)
DEFAULT_BUILTIN_FONT = "china-s"

_BUILTIN_BY_TARGET: Dict[str, str] = {
    "zh-CN": "china-s",
    "zh-TW": "china-t",
    "ja": "japan",
    "ko": "korea",
}

# (sans, bold, italic) -> Windows font file, chosen to approximate the original
# Text Block's weight and serif/sans family.  Chinese has no true italic face,
# so 楷体 (KaiTi) stands in for emphasis, a common Chinese typographic convention.
_SYSTEM_FONTS: Dict[str, Dict[Tuple[bool, bool, bool], str]] = {
    "zh-CN": {
        (False, False, False): "simsun.ttc",
        (False, True, False): "simhei.ttf",
        (False, False, True): "simkai.ttf",
        (False, True, True): "simhei.ttf",
        (True, False, False): "msyh.ttc",
        (True, True, False): "msyhbd.ttc",
        (True, False, True): "simkai.ttf",
        (True, True, True): "msyhbd.ttc",
    },
    "zh-TW": {
        (False, False, False): "msjh.ttc",
        (False, True, False): "msjhbd.ttc",
        (False, False, True): "msjh.ttc",
        (False, True, True): "msjhbd.ttc",
        (True, False, False): "msjh.ttc",
        (True, True, False): "msjhbd.ttc",
        (True, False, True): "msjh.ttc",
        (True, True, True): "msjhbd.ttc",
    },
    "ja": {
        (False, False, False): "msgothic.ttc",
        (False, True, False): "YuGothB.ttc",
        (False, False, True): "msgothic.ttc",
        (False, True, True): "YuGothB.ttc",
        (True, False, False): "YuGothR.ttc",
        (True, True, False): "YuGothB.ttc",
        (True, False, True): "YuGothR.ttc",
        (True, True, True): "YuGothB.ttc",
    },
    "ko": {
        (False, False, False): "malgun.ttf",
        (False, True, False): "malgunbd.ttf",
        (False, False, True): "malgun.ttf",
        (False, True, True): "malgunbd.ttf",
        (True, False, False): "malgun.ttf",
        (True, True, False): "malgunbd.ttf",
        (True, False, True): "malgun.ttf",
        (True, True, True): "malgunbd.ttf",
    },
}


@dataclass(frozen=True)
class FontChoice:
    name: str
    file: Optional[str] = None
    buffer: Optional[bytes] = None


_font_buffers: Dict[str, bytes] = {}
_resolved_fonts: Dict[Tuple[str, bool, bool, bool], FontChoice] = {}
_font_descenders: Dict[str, float] = {}


def font_for_target(target_language: str) -> str:
    return _BUILTIN_BY_TARGET.get(target_language, DEFAULT_BUILTIN_FONT)


def _font_buffer(fontname: str) -> bytes:
    buffer = _font_buffers.get(fontname)
    if buffer is None:
        buffer = fitz.Font(fontname=fontname).buffer
        _font_buffers[fontname] = buffer
    return buffer


def _fonts_dir() -> str:
    return os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")


def _font_descender(font: FontChoice) -> float:
    cached = _font_descenders.get(font.name)
    if cached is not None:
        return cached
    if font.file:
        loaded = fitz.Font(fontfile=font.file)
    elif font.buffer:
        loaded = fitz.Font(fontbuffer=font.buffer)
    else:
        loaded = fitz.Font(fontname=font.name)
    # PyMuPDF reserves descender space below the last baseline when it measures
    # whether a text box fits.
    descender = max(0.0, -float(loaded.descender or 0.0))
    _font_descenders[font.name] = descender
    return descender


def _resolve_font(
    target_language: str, serif: bool, bold: bool, italic: bool
) -> FontChoice:
    key = (target_language, serif, bold, italic)
    cached = _resolved_fonts.get(key)
    if cached is not None:
        return cached

    filename = _SYSTEM_FONTS.get(target_language, {}).get((not serif, bold, italic))
    path = os.path.join(_fonts_dir(), filename) if filename else None
    if path and os.path.exists(path):
        digest = hashlib.md5(path.encode("utf-8")).hexdigest()[:8].upper()
        choice = FontChoice("WRF" + digest, file=path)
    else:
        builtin = font_for_target(target_language)
        choice = FontChoice("WRF" + builtin.replace("-", "").upper(), buffer=_font_buffer(builtin))

    _resolved_fonts[key] = choice
    return choice


def _text_color(color: int):
    if not color:
        return (0.0, 0.0, 0.0)
    return fitz.sRGB_to_pdf(color & 0xFFFFFF)


def _render_text(block: TextBlock, text: str) -> str:
    text = text.replace("\u2581", " ").strip()
    if (
        block.rotation == 0
        and block.first_line_indent > 0
        and block.align == fitz.TEXT_ALIGN_LEFT
    ):
        spaces = "\u3000" * max(1, int(round(block.first_line_indent)))
        text = spaces + text
    return text


def _insert_full_text(
    page: "fitz.Page",
    rect: "fitz.Rect",
    text: str,
    font: FontChoice,
    block: TextBlock,
    start_size: float,
    min_size: float,
) -> bool:
    if block.drop_cap:
        rect = fitz.Rect(rect.x0, rect.y0, rect.x1, rect.y1 + 0.6 * start_size)
    color = _text_color(block.color)
    options = {
        "fontname": font.name,
        "color": color,
        "align": block.align,
        "lineheight": 1.0 if block.drop_cap else block.line_height,
        "rotate": block.rotation,
    }
    text = _render_text(block, text)
    size = max(start_size, min_size)
    tolerance = (
        start_size * max(0.0, block.line_height - 1.0)
        + start_size * _font_descender(font)
        + 0.5
    )
    fit_rect = fitz.Rect(rect.x0, rect.y0, rect.x1, rect.y1 + tolerance)
    if page.insert_textbox(fit_rect, text, fontsize=size, **options) >= 0:
        return True
    size -= 0.5
    while size >= min_size:
        spare = page.insert_textbox(rect, text, fontsize=size, **options)
        if spare >= 0:
            return True
        size -= 0.5

    clipped = text
    while len(clipped) > 1:
        clipped = clipped[: -max(1, len(clipped) // 10)]
        if page.insert_textbox(rect, clipped + "…", fontsize=min_size, **options) >= 0:
            break
    page.draw_circle(
        fitz.Point(rect.x1 - 4, rect.y1 - 4),
        2.5,
        color=MARKER_COLOR,
        fill=MARKER_COLOR,
        width=0.5,
    )
    return False


def build_translated(
    doc: "fitz.Document",
    translations: List[Tuple[TextBlock, str]],
    target_language: str,
    min_font_size: float,
) -> int:
    by_page: Dict[int, List[Tuple[TextBlock, str, FontChoice]]] = {}
    for block, translated in translations:
        font = _resolve_font(
            target_language, block.serif, block.bold, block.italic
        )
        by_page.setdefault(block.page_index, []).append((block, translated, font))

    clipped = 0
    for page in doc:
        items = by_page.get(page.number)
        if not items:
            continue
        for block, _, _ in items:
            boxes = block.redact_bboxes or (block.bbox,)
            for box in boxes:
                page.add_redact_annot(
                    fitz.Rect(box[0] - 0.5, box[1] - 0.5, box[2] + 0.5, box[3] + 0.5),
                    fill=False,
                )
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        )
        inserted: Dict[str, FontChoice] = {}
        for _, _, font in items:
            if font.name not in inserted:
                page.insert_font(
                    fontname=font.name, fontfile=font.file, fontbuffer=font.buffer
                )
                inserted[font.name] = font
        for block, translated, font in items:
            if not _insert_full_text(
                page,
                fitz.Rect(block.bbox),
                translated,
                font,
                block,
                block.font_size,
                min_font_size,
            ):
                clipped += 1
    return clipped
