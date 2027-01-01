import fitz
import pytest

from wavreader_sidecar import rebuild
from wavreader_sidecar.paper import TextBlock, page_text_blocks

TITLE_FONT_SIZE = 17.2
TITLE_LINE_HEIGHT = 1.16
TITLE_TRANSLATION = "用于图像识别的全局注意力机制在多种视觉任务中取得显著效果"


def _raw_blocks(page):
    return [block for block in page.get_text("dict")["blocks"] if block.get("type") == 0]


def test_same_baseline_heading_number_and_title_merge_into_one_line():
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    heading_size = 17.2
    page.insert_text(fitz.Point(72, 100), "2", fontsize=heading_size, fontname="helv")
    title_x = (
        72
        + fitz.get_text_length("2", fontname="helv", fontsize=heading_size)
        + heading_size
    )
    page.insert_text(fitz.Point(title_x, 100), "Related Works", fontsize=heading_size, fontname="helv")
    page.insert_text(fitz.Point(72, 140), "4.1", fontsize=12, fontname="helv")
    page.insert_text(fitz.Point(100, 140), "Classification on ImageNet", fontsize=12, fontname="helv")

    raw_blocks = _raw_blocks(page)
    assert len(raw_blocks) == 2
    for raw_block in raw_blocks:
        assert len(raw_block["lines"]) == 2

    blocks = page_text_blocks(page)

    assert [block.text for block in blocks] == [
        "2 Related Works",
        "4.1 Classification on ImageNet",
    ]
    for block, raw_block in zip(blocks, raw_blocks):
        assert "\n" not in block.text
        assert block.redact_bboxes == (block.bbox,)
        lines = raw_block["lines"]
        assert block.bbox == pytest.approx(
            (
                min(line["bbox"][0] for line in lines),
                min(line["bbox"][1] for line in lines),
                max(line["bbox"][2] for line in lines),
                max(line["bbox"][3] for line in lines),
            )
        )
    assert blocks[0].font_size == pytest.approx(17.2)
    doc.close()


def test_same_baseline_table_cells_become_separate_blocks_with_own_x_ranges():
    columns = [
        (72.0, "Architecture"),
        (190.0, "Parameters"),
        (300.0, "FLOPs"),
        (400.0, "Top-1 Error (%)"),
        (500.0, "Top-5 Error (%)"),
    ]
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    for row in range(2):
        baseline = 177.0 + row * 16.0
        for x, header in columns:
            page.insert_text(
                fitz.Point(x, baseline),
                header if row == 0 else f"row{row}",
                fontsize=8,
                fontname="helv",
            )

    raw_blocks = _raw_blocks(page)
    assert any(len(raw_block["lines"]) == len(columns) for raw_block in raw_blocks)
    raw_header_lines = raw_blocks[0]["lines"]

    blocks = page_text_blocks(page)

    assert len(blocks) == 2 * len(columns)
    header_blocks = blocks[: len(columns)]
    assert [block.text for block in header_blocks] == [
        header for _, header in columns
    ]
    for block, raw_line, (x, _) in zip(header_blocks, raw_header_lines, columns):
        assert block.bbox == pytest.approx(tuple(raw_line["bbox"]))
        assert block.bbox[0] == pytest.approx(x)
        assert block.redact_bboxes == (block.bbox,)
        assert "\n" not in block.text
    assert header_blocks[0].bbox[2] < columns[1][0]
    assert all(block.bbox[0] >= columns[1][0] for block in header_blocks[1:])
    doc.close()


def test_table_header_cells_with_1_2_to_1_27_font_size_gaps_split_into_blocks():
    headers = [
        "Architecture",
        "Parameters",
        "FLOPs",
        "Top-1 Error (%)",
        "Top-5 Error (%)",
    ]
    gap_factors = [1.2, 1.23, 1.25, 1.27]
    font_size = 8.0
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    x = 72.0
    for index, header in enumerate(headers):
        page.insert_text(
            fitz.Point(x, 177), header, fontsize=font_size, fontname="helv"
        )
        x += fitz.get_text_length(header, fontname="helv", fontsize=font_size)
        if index < len(gap_factors):
            x += gap_factors[index] * font_size

    raw_blocks = _raw_blocks(page)
    assert len(raw_blocks) == 1
    raw_lines = raw_blocks[0]["lines"]
    assert len(raw_lines) == len(headers)
    raw_gap_factors = [
        (next_line["bbox"][0] - line["bbox"][2]) / font_size
        for line, next_line in zip(raw_lines, raw_lines[1:])
    ]
    assert raw_gap_factors == pytest.approx(gap_factors, abs=0.01)

    blocks = page_text_blocks(page)

    assert [block.text for block in blocks] == headers
    for block, raw_line in zip(blocks, raw_lines):
        assert block.bbox == pytest.approx(tuple(raw_line["bbox"]))
        assert block.redact_bboxes == (block.bbox,)
        assert "\n" not in block.text
    doc.close()


def test_section_number_and_title_with_one_font_size_gap_still_merge():
    font_size = 12.0
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(fitz.Point(72, 140), "4.1", fontsize=font_size, fontname="helv")
    title_x = (
        72
        + fitz.get_text_length("4.1", fontname="helv", fontsize=font_size)
        + font_size
    )
    page.insert_text(
        fitz.Point(title_x, 140),
        "Classification on ImageNet",
        fontsize=font_size,
        fontname="helv",
    )

    raw_lines = _raw_blocks(page)[0]["lines"]
    assert len(raw_lines) == 2
    gap = raw_lines[1]["bbox"][0] - raw_lines[0]["bbox"][2]
    assert gap == pytest.approx(font_size, abs=0.01)

    blocks = page_text_blocks(page)

    assert [block.text for block in blocks] == ["4.1 Classification on ImageNet"]
    assert "\n" not in blocks[0].text
    doc.close()


def _title_block():
    bbox = (
        72.0,
        72.0,
        523.0,
        72.0 + TITLE_FONT_SIZE + TITLE_FONT_SIZE * TITLE_LINE_HEIGHT,
    )
    return TextBlock(
        page_index=0,
        bbox=bbox,
        text="Global Attention Mechanism for Image Recognition",
        font_size=TITLE_FONT_SIZE,
        line_height=TITLE_LINE_HEIGHT,
    )


def _rebuild_title(translation, min_font_size=6.0):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    clipped = rebuild.build_translated(
        doc, [(_title_block(), translation)], "zh-CN", min_font_size
    )
    return doc, page, clipped


def _page_spans(page):
    return [
        span
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
    ]


def test_two_line_title_keeps_font_size_with_line_height_tolerance():
    doc, page, clipped = _rebuild_title(TITLE_TRANSLATION)
    try:
        assert clipped == 0
        spans = _page_spans(page)
        assert spans
        assert all(
            span["size"] == pytest.approx(TITLE_FONT_SIZE, abs=0.1)
            for span in spans
        )
        assert page.get_drawings() == []
        lines = [
            line
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
        ]
        assert len(lines) == 2
        assert lines[0]["bbox"][1] == pytest.approx(_title_block().bbox[1], abs=1.0)
    finally:
        doc.close()


def test_longer_translation_still_shrinks_without_clipping():
    doc, page, clipped = _rebuild_title(TITLE_TRANSLATION * 2)
    try:
        assert clipped == 0
        assert page.get_drawings() == []
        spans = _page_spans(page)
        assert spans
        assert all(6.0 <= span["size"] < TITLE_FONT_SIZE - 0.5 for span in spans)
    finally:
        doc.close()


def test_overlong_translation_shrinks_to_minimum_and_marks_clipping():
    doc, page, clipped = _rebuild_title(TITLE_TRANSLATION * 30)
    try:
        assert clipped == 1
        spans = _page_spans(page)
        assert spans
        assert all(span["size"] == pytest.approx(6.0, abs=0.2) for span in spans)
        assert page.get_drawings()
    finally:
        doc.close()
