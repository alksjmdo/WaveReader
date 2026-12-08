import fitz

from wavreader_sidecar import CoreFacade

EMBEDDED = {"ttf", "otf", "cff", "ttc"}


class ChineseEngine:
    def test_connection(self):
        raise AssertionError("not used")

    def translate(self, text, target_language, source_language):
        return "这是用于测试的中文译文。"


def _generate(paper, cache_root):
    facade = CoreFacade(engine=ChineseEngine())
    return facade.generate_translation(
        path=paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=cache_root,
        key="test-key",
        source_language="en",
        concurrency=1,
    )


def test_generated_pdf_embeds_the_cjk_font(text_paper, tmp_path):
    """pdf.js cannot render the built-in non-embedded CJK font; embedding is the fix."""
    result = _generate(text_paper, str(tmp_path))
    assert result.complete and result.translated_path

    document = fitz.open(result.translated_path)
    try:
        fonts = [
            font
            for page in document
            for font in page.get_fonts(full=True)
        ]
        embedded = [font for font in fonts if font[1] in EMBEDDED]
        assert embedded, f"no embedded font in {fonts}"
        text = "".join(page.get_text() for page in document)
        assert "中文译文" in text
    finally:
        document.close()
