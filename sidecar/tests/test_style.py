import statistics

import fitz

from wavreader_sidecar import CoreFacade

ALPHA_TRANSLATION = (
    "阿尔法段落译文用于验证样式字号颜色与行距是否按原文保留，"
    "这是一段较长的中文内容，应当自动换行成多行，从而可以测量行间距是否正确。"
)
HEADING_TRANSLATION = "居中标题译文"
ITALIC_TRANSLATION = "贝塔斜体译文"


class StyleEngine:
    def test_connection(self):
        raise AssertionError("not used")

    def translate(self, text, target_language, source_language):
        if "Alpha" in text:
            return ALPHA_TRANSLATION
        if "Centered" in text:
            return HEADING_TRANSLATION
        if "Beta" in text:
            return ITALIC_TRANSLATION
        return "其他译文"


def _generate(paper, cache_root):
    facade = CoreFacade(engine=StyleEngine())
    return facade.generate_translation(
        path=paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=cache_root,
        key="test-key",
        source_language="en",
        concurrency=1,
    )


def _block_with(page, needle):
    for block in page.get_text("dict")["blocks"]:
        text = "".join(
            span["text"] for line in block.get("lines", []) for span in line["spans"]
        )
        if needle in text:
            return block
    raise AssertionError(f"block containing {needle!r} not found")


def _span_with(page, needle):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                if needle in span["text"]:
                    return span
    raise AssertionError(f"span containing {needle!r} not found")


def _rgb(color):
    return ((color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF)


def _close_color(left, right):
    return all(abs(a - b) <= 2 for a, b in zip(_rgb(left), _rgb(right)))


def test_generate_preserves_block_font_size_color_and_style(styled_paper, tmp_path):
    result = _generate(styled_paper, str(tmp_path))
    assert result.complete and result.translated_path

    source = fitz.open(styled_paper)
    translated = fitz.open(result.translated_path)
    try:
        page = translated[0]

        body = _span_with(page, "阿尔法段落")
        source_body = _span_with(source[0], "Alpha")
        assert "SimSun" in body["font"]
        assert abs(body["size"] - 11.0) <= 0.6
        assert _close_color(body["color"], source_body["color"])

        heading = _span_with(page, "居中标题")
        assert "Bold" in heading["font"] and heading["flags"] & 16
        assert "YaHei" in heading["font"]
        assert abs(heading["size"] - 20.0) <= 0.6
        heading_line = _block_with(page, "居中标题")["lines"][0]
        center = (heading_line["bbox"][0] + heading_line["bbox"][2]) / 2
        assert abs(center - page.rect.width / 2) <= 6

        italic = _span_with(page, "贝塔斜体")
        source_italic = _span_with(source[0], "Beta")
        assert "KaiTi" in italic["font"]
        assert abs(italic["size"] - 12.0) <= 0.6
        assert _close_color(italic["color"], source_italic["color"])
    finally:
        source.close()
        translated.close()


def test_generate_preserves_line_spacing(styled_paper, tmp_path):
    result = _generate(styled_paper, str(tmp_path))
    assert result.complete and result.translated_path

    translated = fitz.open(result.translated_path)
    try:
        block = _block_with(translated[0], "阿尔法段落")
        origins = [line["spans"][0]["origin"][1] for line in block["lines"]]
        assert len(origins) >= 2, "expected the body paragraph to wrap onto two lines"
        gaps = [origins[i + 1] - origins[i] for i in range(len(origins) - 1)]
        size = block["lines"][0]["spans"][0]["size"]
        ratio = statistics.median(gaps) / size
        assert 1.2 <= ratio <= 1.8, f"line spacing ratio {ratio:.2f} out of range"
    finally:
        translated.close()
