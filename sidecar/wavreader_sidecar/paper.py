from dataclasses import dataclass
from typing import List, Tuple

import fitz
from langdetect import DetectorFactory, LangDetectException, detect

DetectorFactory.seed = 0


class PaperError(Exception):
    """A Paper could not be opened or read."""


@dataclass(frozen=True)
class TextBlock:
    page_index: int
    bbox: Tuple[float, float, float, float]
    text: str
    fonts: Tuple[str, ...] = ()
    font_size: float = 11.0


@dataclass(frozen=True)
class PageInfo:
    page_index: int
    text_block_count: int


@dataclass(frozen=True)
class PaperInfo:
    page_count: int
    text_extractable: bool
    source_language: str
    pages: List[PageInfo]


def page_text_blocks(page: "fitz.Page") -> List[TextBlock]:
    blocks: List[TextBlock] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        line_texts: List[str] = []
        fonts = set()
        max_size = 0.0
        for line in block.get("lines", []):
            parts: List[str] = []
            for span in line.get("spans", []):
                parts.append(span.get("text", ""))
                fonts.add(span.get("font", ""))
                max_size = max(max_size, float(span.get("size", 0.0)))
            line_texts.append("".join(parts))
        text = "\n".join(line_texts).strip()
        if not text:
            continue
        blocks.append(
            TextBlock(
                page_index=page.number,
                bbox=tuple(block.get("bbox", (0.0, 0.0, 0.0, 0.0))),
                text=text,
                fonts=tuple(sorted(font for font in fonts if font)),
                font_size=max_size or 11.0,
            )
        )
    return blocks


def blocks_from_document(doc: "fitz.Document") -> List[TextBlock]:
    blocks: List[TextBlock] = []
    for page in doc:
        blocks.extend(page_text_blocks(page))
    return blocks


def detect_source_language(text: str) -> str:
    sample = text.strip()
    if not sample:
        return "unknown"
    try:
        return detect(sample)
    except LangDetectException:
        return "unknown"


def extract_paper(path: str) -> PaperInfo:
    try:
        doc = fitz.open(path)
    except Exception as exc:
        raise PaperError(f"无法打开该 PDF：{exc}") from exc
    try:
        pages: List[PageInfo] = []
        texts: List[str] = []
        for page in doc:
            blocks = page_text_blocks(page)
            texts.extend(block.text for block in blocks)
            pages.append(PageInfo(page_index=page.number, text_block_count=len(blocks)))
        text_extractable = any(page.text_block_count > 0 for page in pages)
        return PaperInfo(
            page_count=doc.page_count,
            text_extractable=text_extractable,
            source_language=detect_source_language("\n".join(texts)),
            pages=pages,
        )
    except Exception as exc:
        raise PaperError(f"无法读取该 PDF：{exc}") from exc
    finally:
        doc.close()
