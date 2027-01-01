import math
import re
import statistics
from dataclasses import dataclass, replace
from typing import Dict, List, Tuple

import fitz
from langdetect import DetectorFactory, LangDetectException, detect

DetectorFactory.seed = 0

FLAG_ITALIC = 2
FLAG_SERIF = 4
FLAG_MONO = 8
FLAG_BOLD = 16

BULLET_MARKERS = set("•·▪◦‣∙-–—*")

_SANS_FONT_HINTS = (
    "sans",
    "san",
    "helv",
    "arial",
    "gothic",
    "verdana",
    "calibri",
    "segoe",
    "futura",
    "roboto",
    "lato",
    "din",
)
_SERIF_FONT_HINTS = (
    "serif",
    "roman",
    "rom",
    "times",
    "georgia",
    "cambria",
    "garamond",
    "book",
)


class PaperError(Exception):
    """A Paper could not be opened or read."""


@dataclass(frozen=True)
class TextBlock:
    page_index: int
    bbox: Tuple[float, float, float, float]
    text: str
    fonts: Tuple[str, ...] = ()
    font_size: float = 11.0
    color: int = 0
    bold: bool = False
    italic: bool = False
    serif: bool = False
    mono: bool = False
    align: int = 0
    line_height: float = 1.2
    rotation: int = 0
    first_line_indent: float = 0.0
    drop_cap: bool = False
    decoration: bool = False
    redact_bboxes: Tuple[Tuple[float, float, float, float], ...] = ()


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


def _weighted_mode(weights: Dict, default):
    if not weights:
        return default
    return max(weights.items(), key=lambda item: (item[1], item[0]))[0]


def _serif_from_name(name: str):
    lowered = (name or "").lower()
    if any(hint in lowered for hint in _SANS_FONT_HINTS):
        return False
    if any(hint in lowered for hint in _SERIF_FONT_HINTS):
        return True
    return None


def _line_text(line: dict) -> str:
    return "".join(span.get("text", "") for span in line.get("spans", []))


def _line_size(line: dict) -> float:
    return max(
        (float(span.get("size", 0.0)) for span in line.get("spans", [])),
        default=0.0,
    )


def _lines_bbox(lines: List[dict], fallback):
    boxes = [line["bbox"] for line in lines if line.get("bbox")]
    if not boxes:
        return fallback
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


SAME_BASELINE_SIZE_FACTOR = 0.35
SAME_LINE_GAP_FACTOR = 0.8
SECTION_NUMBER_GAP_FACTOR = 1.5
_SECTION_NUMBER_PATTERN = re.compile(r"^(?:\d+(?:\.\d+)*|[A-Z](?:\.\d+)*)$")


def _is_section_number(text: str) -> bool:
    return bool(_SECTION_NUMBER_PATTERN.match(text.strip()))


def _line_origin_y(line: dict) -> float:
    for span in line.get("spans", []):
        origin = span.get("origin")
        if origin:
            return float(origin[1])
    bbox = line.get("bbox")
    if bbox:
        return (float(bbox[1]) + float(bbox[3])) / 2
    return 0.0


def _same_baseline(first: dict, second: dict) -> bool:
    size = min(_line_size(first) or 1.0, _line_size(second) or 1.0)
    tolerance = max(1.5, SAME_BASELINE_SIZE_FACTOR * size)
    return abs(_line_origin_y(first) - _line_origin_y(second)) <= tolerance


def _visual_lines(lines: List[dict]) -> List[List[dict]]:
    groups: List[List[dict]] = []
    for line in lines:
        for group in groups:
            if _same_baseline(group[0], line):
                group.append(line)
                break
        else:
            groups.append([line])
    return groups


def _cluster_text(cluster: List[dict]) -> str:
    return " ".join(
        text for text in (_line_text(line).strip() for line in cluster) if text
    )


def _split_visual_line_segments(lines: List[dict]) -> List[List[dict]]:
    ordered = sorted(
        lines, key=lambda line: line.get("bbox", (0.0, 0.0, 0.0, 0.0))[0]
    )
    clusters: List[List[dict]] = [[ordered[0]]]
    for line in ordered[1:]:
        previous = clusters[-1]
        previous_boxes = [
            segment["bbox"] for segment in previous if segment.get("bbox")
        ]
        previous_right = (
            max(float(box[2]) for box in previous_boxes) if previous_boxes else 0.0
        )
        left = float(line.get("bbox", (0.0, 0.0, 0.0, 0.0))[0])
        size = max(_line_size(previous[-1]), _line_size(line), 1.0)
        gap_factor = SAME_LINE_GAP_FACTOR
        if _is_section_number(_cluster_text(previous)):
            gap_factor = max(gap_factor, SECTION_NUMBER_GAP_FACTOR)
        if left - previous_right <= gap_factor * size:
            previous.append(line)
        else:
            clusters.append([line])
    return clusters


def _merge_line_segments(segments: List[dict]) -> dict:
    if len(segments) == 1:
        return segments[0]
    spans: List[dict] = []
    for segment in segments:
        segment_spans = segment.get("spans", [])
        if spans and segment_spans:
            previous_text = spans[-1].get("text", "")
            next_text = segment_spans[0].get("text", "")
            if (
                previous_text
                and not previous_text[-1].isspace()
                and next_text
                and not next_text[0].isspace()
            ):
                spacer = dict(spans[-1])
                spacer["text"] = " "
                spans.append(spacer)
        spans.extend(segment_spans)
    return {
        "bbox": _lines_bbox(segments, segments[0].get("bbox", (0.0, 0.0, 0.0, 0.0))),
        "dir": segments[0].get("dir", (1.0, 0.0)),
        "spans": spans,
    }


def _split_body_blocks(body_lines: List[dict]) -> List[List[dict]]:
    if _block_rotation(body_lines) != 0:
        return [body_lines]
    blocks: List[List[dict]] = []
    pending: List[dict] = []
    for visual_line in _visual_lines(body_lines):
        clusters = _split_visual_line_segments(visual_line)
        if len(clusters) == 1:
            pending.append(_merge_line_segments(clusters[0]))
            continue
        if pending:
            blocks.append(pending)
            pending = []
        for cluster in clusters:
            blocks.append([_merge_line_segments(cluster)])
    if pending:
        blocks.append(pending)
    return blocks


def _line_rotation(line: dict) -> int:
    dx, dy = line.get("dir", (1.0, 0.0))
    angle = math.degrees(math.atan2(-dy, dx))
    return int(round(angle / 90.0) * 90) % 360


def _block_rotation(lines: List[dict]) -> int:
    return _line_rotation(lines[0]) if lines else 0


def _block_style(lines: List[dict], page_width: float, bbox) -> Dict:
    size_weights: Dict[float, int] = {}
    color_weights: Dict[int, int] = {}
    bold_chars = italic_chars = serif_chars = mono_chars = total = 0
    for line in lines:
        for span in line.get("spans", []):
            text = span.get("text", "")
            count = len(text)
            if not count:
                continue
            total += count
            size = round(float(span.get("size", 0.0)), 1)
            if size > 0:
                size_weights[size] = size_weights.get(size, 0) + count
            color = int(span.get("color", 0))
            color_weights[color] = color_weights.get(color, 0) + count
            flags = int(span.get("flags", 0))
            bold_chars += count if flags & FLAG_BOLD else 0
            italic_chars += count if flags & FLAG_ITALIC else 0
            serif = _serif_from_name(span.get("font", ""))
            if serif is None:
                serif = bool(flags & FLAG_SERIF)
            serif_chars += count if serif else 0
            mono_chars += count if flags & FLAG_MONO else 0

    font_size = _weighted_mode(size_weights, 11.0)
    if len(lines) <= 2 and size_weights:
        largest = max(size_weights)
        if largest <= 1.4 * font_size:
            font_size = largest
    half = total / 2 if total else 0
    return {
        "font_size": font_size,
        "color": _weighted_mode(color_weights, 0),
        "bold": bold_chars > half,
        "italic": italic_chars > half,
        "serif": serif_chars > half,
        "mono": mono_chars > half,
        "align": _block_alignment(lines, bbox, page_width),
        "line_height": _block_line_height(lines, font_size),
        "rotation": _block_rotation(lines),
        "first_line_indent": _first_line_indent(lines, bbox, font_size),
    }


def _first_line_indent(lines: List[dict], bbox, font_size: float) -> float:
    if len(lines) < 2 or font_size <= 0:
        return 0.0
    left = bbox[0]
    gaps = [
        line["bbox"][0] - left
        for line in lines
        if _line_text(line).strip() and line.get("bbox")
    ]
    if len(gaps) < 2:
        return 0.0
    extra = gaps[0] - statistics.median(gaps[1:])
    if extra > 0.8 * font_size and extra < 4 * font_size:
        return extra / font_size
    return 0.0


def _is_marker(line: dict) -> bool:
    text = _line_text(line).strip()
    if not text or len(text) > 2:
        return False
    return text[0] in BULLET_MARKERS or not any(char.isalnum() for char in text)


def _block_alignment(lines: List[dict], bbox, page_width: float) -> int:
    text_lines = [line for line in lines if _line_text(line).strip()]
    if not text_lines:
        return fitz.TEXT_ALIGN_LEFT
    left, _, right, _ = bbox
    width = right - left
    tolerance = max(1.5, 0.02 * width)

    if len(text_lines) == 1:
        line = text_lines[0]["bbox"]
        center = (line[0] + line[2]) / 2
        if abs(center - page_width / 2) <= max(6.0, 0.05 * page_width):
            return fitz.TEXT_ALIGN_CENTER
        if right - line[2] <= tolerance and line[0] - left > 3 * tolerance:
            return fitz.TEXT_ALIGN_RIGHT
        return fitz.TEXT_ALIGN_LEFT

    body = [line for line in text_lines if not _is_marker(line)]
    if not body:
        return fitz.TEXT_ALIGN_LEFT

    left_gaps = [line["bbox"][0] - left for line in body]
    right_gaps = [right - line["bbox"][2] for line in body]
    markers = len(body) != len(text_lines)

    if markers and min(left_gaps) > tolerance:
        spread = max(left_gaps) - min(left_gaps)
        if spread <= 2 * tolerance:
            return fitz.TEXT_ALIGN_LEFT

    centered = sum(
        1
        for left_gap, right_gap in zip(left_gaps, right_gaps)
        if left_gap > tolerance
        and right_gap > tolerance
        and abs(left_gap - right_gap) <= tolerance
    )
    if centered * 2 > len(body):
        return fitz.TEXT_ALIGN_CENTER

    right_flush = sum(1 for right_gap in right_gaps if right_gap <= tolerance)
    left_flush = sum(1 for left_gap in left_gaps if left_gap <= tolerance)
    ragged_left = max(left_gaps) - min(left_gaps) > 2 * tolerance
    if right_flush * 2 > len(body) and left_flush * 2 <= len(body) and ragged_left:
        return fitz.TEXT_ALIGN_RIGHT
    return fitz.TEXT_ALIGN_LEFT


def _split_markers(lines: List[dict]) -> Tuple[List[dict], List[dict]]:
    markers: List[dict] = []
    body: List[dict] = []
    for line in lines:
        if _is_marker(line):
            markers.append(line)
        else:
            body.append(line)
    return markers, body


def _split_drop_caps(lines: List[dict]) -> Tuple[List[dict], List[dict]]:
    if len(lines) < 2:
        return [], lines
    size_weights: Dict[float, int] = {}
    for line in lines:
        for span in line.get("spans", []):
            count = len(span.get("text", ""))
            size = round(float(span.get("size", 0.0)), 1)
            if count and size > 0:
                size_weights[size] = size_weights.get(size, 0) + count
    base = _weighted_mode(size_weights, 0.0)
    if base <= 0:
        return [], lines

    drops: List[dict] = []
    body: List[dict] = []
    for line in lines:
        text = _line_text(line).strip()
        if len(text) <= 2 and _line_size(line) >= 1.8 * base:
            drops.append(line)
        else:
            body.append(line)
    return drops, body


def _block_line_height(lines: List[dict], font_size: float) -> float:
    origins = [
        line["spans"][0]["origin"][1]
        for line in lines
        if line.get("spans") and line["spans"][0].get("origin")
    ]
    gaps = [
        origins[index + 1] - origins[index]
        for index in range(len(origins) - 1)
        if origins[index + 1] - origins[index] > 0
    ]
    if not gaps or font_size <= 0:
        return 1.0
    return min(3.0, max(1.0, statistics.median(gaps) / font_size))


def _text_block(
    page: "fitz.Page",
    lines: List[dict],
    bbox,
    drop_cap: bool = False,
    decoration: bool = False,
) -> TextBlock:
    line_texts: List[str] = []
    fonts = set()
    redact = []
    for line in lines:
        parts: List[str] = []
        for span in line.get("spans", []):
            parts.append(span.get("text", ""))
            fonts.add(span.get("font", ""))
        line_texts.append("".join(parts))
        if line.get("bbox") and _line_text(line).strip():
            redact.append(tuple(line["bbox"]))
    style = _block_style(lines, page.rect.width, bbox)
    return TextBlock(
        page_index=page.number,
        bbox=bbox,
        text="\n".join(line_texts).strip(),
        fonts=tuple(sorted(font for font in fonts if font)),
        drop_cap=drop_cap,
        decoration=decoration,
        redact_bboxes=tuple(redact),
        **style,
    )


def _attach_drop_caps(blocks: List[TextBlock]) -> List[TextBlock]:
    prefixes: Dict[int, str] = {}
    for drop in blocks:
        if not drop.drop_cap:
            continue
        drop_width = max(1.0, drop.bbox[2] - drop.bbox[0])
        target_index = None
        target_top = None
        for index, candidate in enumerate(blocks):
            if candidate is drop or candidate.drop_cap or candidate.decoration:
                continue
            if candidate.page_index != drop.page_index or not candidate.redact_bboxes:
                continue
            first = candidate.redact_bboxes[0]
            if first[1] < drop.bbox[1] - 1 or first[1] > drop.bbox[3]:
                continue
            if first[0] < drop.bbox[2] - 1 or first[0] > drop.bbox[2] + 2 * drop_width:
                continue
            if target_top is None or first[1] < target_top:
                target_index = index
                target_top = first[1]
        if target_index is not None:
            prefixes[target_index] = prefixes.get(target_index, "") + drop.text.strip()
    if not prefixes:
        return blocks

    merged: List[TextBlock] = []
    for index, block in enumerate(blocks):
        prefix = prefixes.get(index)
        if not prefix:
            merged.append(block)
            continue
        text = block.text
        looks_like_small_caps = (
            len(text) >= 2 and text[0].isupper() and (text[1].islower() or text[1].isspace())
        )
        if looks_like_small_caps:
            text = prefix + text[0].lower() + text[1:]
        else:
            text = prefix + text
        merged.append(replace(block, text=text))
    return merged


def page_text_blocks(page: "fitz.Page") -> List[TextBlock]:
    blocks: List[TextBlock] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        lines = block.get("lines", [])
        if not any(_line_text(line).strip() for line in lines):
            continue
        fallback = tuple(block.get("bbox", (0.0, 0.0, 0.0, 0.0)))
        marker_lines, remaining = _split_markers(lines)
        for line in marker_lines:
            text_block = _text_block(page, [line], tuple(line["bbox"]), decoration=True)
            if text_block.text:
                blocks.append(text_block)
        drop_lines, body_lines = _split_drop_caps(remaining)
        for line in drop_lines:
            text_block = _text_block(page, [line], tuple(line["bbox"]), drop_cap=True)
            if text_block.text:
                blocks.append(text_block)
        for block_lines in _split_body_blocks(body_lines):
            text_block = _text_block(
                page, block_lines, _lines_bbox(block_lines, fallback)
            )
            if text_block.text:
                blocks.append(text_block)
    return _attach_drop_caps(blocks)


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
