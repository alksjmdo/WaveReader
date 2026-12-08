from typing import Dict, List, Tuple

import fitz

from .paper import TextBlock

FONT_BY_TARGET: Dict[str, str] = {
    "zh-CN": "china-s",
    "zh-TW": "china-t",
    "ja": "japan",
    "ko": "korea",
}
DEFAULT_FONT = "china-s"
MARKER_COLOR = (0.85, 0.42, 0.1)
EMBED_FONT_NAME = "WRCJK"

_font_buffers: Dict[str, bytes] = {}


def font_for_target(target_language: str) -> str:
    return FONT_BY_TARGET.get(target_language, DEFAULT_FONT)


def _font_buffer(fontname: str) -> bytes:
    buffer = _font_buffers.get(fontname)
    if buffer is None:
        buffer = fitz.Font(fontname=fontname).buffer
        _font_buffers[fontname] = buffer
    return buffer


def _insert_full_text(
    page: "fitz.Page",
    rect: "fitz.Rect",
    text: str,
    fontname: str,
    start_size: float,
    min_size: float,
) -> bool:
    size = max(start_size, min_size)
    while size >= min_size:
        spare = page.insert_textbox(
            rect, text, fontname=fontname, fontsize=size, color=(0, 0, 0)
        )
        if spare >= 0:
            return True
        size -= 0.5

    clipped = text
    while len(clipped) > 1:
        clipped = clipped[: -max(1, len(clipped) // 10)]
        if page.insert_textbox(
            rect, clipped + "…", fontname=fontname, fontsize=min_size, color=(0, 0, 0)
        ) >= 0:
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
    source_font = font_for_target(target_language)
    font_buffer = _font_buffer(source_font)
    by_page: Dict[int, List[Tuple[TextBlock, str]]] = {}
    for block, translated in translations:
        by_page.setdefault(block.page_index, []).append((block, translated))

    clipped = 0
    for page in doc:
        items = by_page.get(page.number)
        if not items:
            continue
        for block, _ in items:
            page.add_redact_annot(fitz.Rect(block.bbox), fill=False)
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        )
        page.insert_font(fontname=EMBED_FONT_NAME, fontbuffer=font_buffer)
        for block, translated in items:
            if not _insert_full_text(
                page,
                fitz.Rect(block.bbox),
                translated,
                EMBED_FONT_NAME,
                block.font_size,
                min_font_size,
            ):
                clipped += 1
    return clipped
