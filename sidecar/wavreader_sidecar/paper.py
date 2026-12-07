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


def _page_text_blocks(page: "fitz.Page") -> List[TextBlock]:
    blocks: List[TextBlock] = []
    for entry in page.get_text("blocks"):
        x0, y0, x1, y1, text, _block_no, block_type = entry
        if block_type != 0:
            continue
        cleaned = text.strip()
        if cleaned:
            blocks.append(
                TextBlock(page_index=page.number, bbox=(x0, y0, x1, y1), text=cleaned)
            )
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
            blocks = _page_text_blocks(page)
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
