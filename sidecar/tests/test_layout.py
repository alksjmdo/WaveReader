import fitz

from wavreader_sidecar import paper
from wavreader_sidecar.classify import is_translatable
from wavreader_sidecar.facade import CoreFacade
from wavreader_sidecar.engines import StubEngine


def _span(text, size=10.0, font="NimbusRomNo9L-Regu", flags=4):
    return {"text": text, "size": size, "font": font, "flags": flags, "color": 0}


def _line(x0, y0, x1, y1, text, size=10.0, font="NimbusRomNo9L-Regu", flags=4, direction=(1.0, 0.0)):
    return {
        "bbox": (x0, y0, x1, y1),
        "dir": direction,
        "spans": [_span(text, size, font, flags)],
    }


def _style(lines):
    bbox = paper._lines_bbox(lines, (0.0, 0.0, 0.0, 0.0))
    return paper._block_style(lines, 595, bbox)


def test_hanging_indent_list_is_left_aligned():
    lines = [
        _line(72, 460, 76, 470, "•"),
        _line(92, 460, 340, 470, "First list item that wraps onto more lines"),
        _line(92, 472, 340, 482, "Second wrapped line of the same item"),
    ]

    assert _style(lines)["align"] == fitz.TEXT_ALIGN_LEFT


def test_right_aligned_block_stays_right_aligned():
    lines = [
        _line(400, 460, 523, 470, "short"),
        _line(300, 472, 523, 482, "a much longer right aligned line"),
    ]

    assert _style(lines)["align"] == fitz.TEXT_ALIGN_RIGHT


def test_first_line_indent_is_measured_in_em():
    lines = [
        _line(90, 580, 360, 590, "Indented first line of a paragraph"),
        _line(72, 592, 360, 602, "Second line starts at the left margin"),
        _line(72, 604, 360, 614, "Third line starts at the left margin"),
    ]

    indent = _style(lines)["first_line_indent"]
    assert 1.5 <= indent <= 2.5


def test_font_name_overrides_bogus_serif_flag():
    sans = _style([_line(72, 72, 300, 82, "Sans heading", 20, "NimbusSanL-Regu", 4)])
    serif = _style([_line(72, 72, 300, 82, "Serif body", 10, "NimbusRomNo9L-Regu", 4)])

    assert sans["serif"] is False
    assert serif["serif"] is True


def test_two_line_heading_keeps_larger_size():
    lines = [
        _line(72, 72, 80, 83, "1", 11, flags=20),
        _line(90, 72, 200, 83, "INTRODUCTION", 11, flags=20),
    ]

    assert _style(lines)["font_size"] == 11.0


def test_drop_cap_is_split_out_and_left_untranslated():
    lines = [
        _line(48, 300, 54, 311, "1", 11, flags=20),
        _line(66, 300, 140, 311, "INTRODUCTION", 11, flags=20),
        _line(48, 320, 69, 348, "A", 28.5),
    ]

    drops, body = paper._split_drop_caps(lines)

    assert [paper._line_text(line) for line in drops] == ["A"]
    assert [paper._line_text(line) for line in body] == ["1", "INTRODUCTION"]
    drop_block = paper.TextBlock(page_index=0, bbox=(48, 320, 69, 348), text="A", drop_cap=True)
    assert is_translatable(drop_block) is False


def test_drop_cap_letter_is_merged_into_the_following_paragraph():
    drop = paper.TextBlock(
        page_index=0,
        bbox=(48, 320, 69, 348),
        text="A",
        drop_cap=True,
        redact_bboxes=((48, 320, 69, 348),),
    )
    paragraph = paper.TextBlock(
        page_index=0,
        bbox=(70, 322, 300, 400),
        text="S the basic feature extractor",
        redact_bboxes=((70, 322, 300, 331), (70, 333, 300, 342)),
    )

    merged = paper._attach_drop_caps([drop, paragraph])

    assert [block.text for block in merged] == ["A", "As the basic feature extractor"]


def test_bullet_marker_is_split_out_of_the_text_block():
    lines = [
        _line(326, 644, 330, 654, "•"),
        _line(342, 644, 564, 654, "We design a novel linear attention mechanism"),
        _line(342, 656, 564, 666, "for computer vision"),
    ]

    markers, body = paper._split_markers(lines)

    assert [paper._line_text(line) for line in markers] == ["•"]
    assert len(body) == 2


def test_rotation_is_read_from_line_direction():
    assert paper._line_rotation({"dir": (1.0, 0.0)}) == 0
    assert paper._line_rotation({"dir": (0.0, -1.0)}) == 90
    assert paper._line_rotation({"dir": (-1.0, 0.0)}) == 180
    assert paper._line_rotation({"dir": (0.0, 1.0)}) == 270


def _generate_stub(paper_path, cache_root):
    facade = CoreFacade(engine=StubEngine())
    return facade.generate_translation(
        path=paper_path,
        engine="deepl",
        target_language="zh-CN",
        cache_root=cache_root,
        key="test-key",
        source_language="en",
        concurrency=1,
    )


def test_rotated_text_is_reinserted_rotated(rotated_paper, tmp_path):
    result = _generate_stub(rotated_paper, str(tmp_path))
    assert result.complete and result.translated_path

    translated = fitz.open(result.translated_path)
    try:
        directions = []
        for block in translated[0].get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"])
                if "arXiv" in text or "zh-CN" in text:
                    directions.append(line["dir"])
        assert directions
        for dx, dy in directions:
            assert abs(dx) <= 0.15 and dy <= -0.9
    finally:
        translated.close()
