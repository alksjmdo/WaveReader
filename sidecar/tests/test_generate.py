import fitz

from wavreader_sidecar import CoreFacade
from wavreader_sidecar.classify import is_translatable
from wavreader_sidecar.engines import StubEngine
from wavreader_sidecar.paper import page_text_blocks


def generate(facade: CoreFacade, paper: str, cache_root: str, **overrides):
    options = {
        "path": paper,
        "engine": "deepl",
        "target_language": "zh-CN",
        "cache_root": cache_root,
        "key": "test-key",
        "source_language": "en",
        "concurrency": 1,
    }
    options.update(overrides)
    return facade.generate_translation(**options)


def called_texts(engine: StubEngine):
    return [call[0] for call in engine.calls]


class FlakyEngine:
    def __init__(self, fail_substring: str) -> None:
        self.fail_substring = fail_substring
        self.failed_once = False
        self.calls = []

    def test_connection(self):
        raise AssertionError("not used")

    def translate(self, text, target_language, source_language):
        self.calls.append(text)
        if self.fail_substring in text and not self.failed_once:
            self.failed_once = True
            raise RuntimeError("网络错误")
        return f"[{target_language}] {text}"


def test_generate_preserves_page_count_and_image_positions(
    facade, rich_paper, tmp_path
):
    result = generate(facade, rich_paper, str(tmp_path))

    assert result.complete is True
    assert result.translated_path

    original = fitz.open(rich_paper)
    translated = fitz.open(result.translated_path)
    try:
        assert translated.page_count == original.page_count == 2
        for source_page, out_page in zip(original, translated):
            source_images = [tuple(image["bbox"]) for image in source_page.get_image_info()]
            out_images = [tuple(image["bbox"]) for image in out_page.get_image_info()]
            assert out_images == source_images
        assert original[1].get_image_info()
    finally:
        original.close()
        translated.close()


def test_generate_translates_prose_and_captions_but_not_technical_blocks(
    facade, rich_paper, stub_engine, tmp_path
):
    result = generate(facade, rich_paper, str(tmp_path))
    texts = called_texts(stub_engine)

    assert any("transformer architecture" in text for text in texts)
    assert any("Figure 1" in text for text in texts)
    assert any("generalize" in text for text in texts)
    assert not any("mc^2" in text for text in texts)
    assert not any("def main" in text for text in texts)
    assert not any(text.strip() == "[12]" for text in texts)

    document = fitz.open(result.translated_path)
    try:
        first = document[0].get_text()
        second = document[1].get_text()
        assert first.count("[zh-CN]") == 2
        assert second.count("[zh-CN]") == 1
        assert "mc^2" in first
        assert "def main" in second
        assert "[12]" in second
    finally:
        document.close()


def test_generate_places_translation_inside_original_box(
    facade, rich_paper, tmp_path
):
    result = generate(facade, rich_paper, str(tmp_path))

    original = fitz.open(rich_paper)
    translated = fitz.open(result.translated_path)
    try:
        for source_page in original:
            original_boxes = [
                fitz.Rect(block.bbox)
                for block in page_text_blocks(source_page)
                if is_translatable(block)
            ]
            hits = translated[source_page.number].search_for("zh-CN")
            assert len(hits) == len(original_boxes)
            for hit in hits:
                assert any(
                    box.x0 - 8 <= hit.x0
                    and hit.x1 <= box.x1 + 8
                    and box.y0 - 8 <= hit.y0
                    and hit.y1 <= box.y1 + 8
                    for box in original_boxes
                )
    finally:
        original.close()
        translated.close()


def test_generate_reuses_cache_without_duplicate_engine_calls(
    facade, rich_paper, stub_engine, tmp_path
):
    first = generate(facade, rich_paper, str(tmp_path))
    calls_after_first = len(stub_engine.calls)

    second = generate(facade, rich_paper, str(tmp_path))

    assert len(stub_engine.calls) == calls_after_first
    assert first.complete is True
    assert second.complete is True
    assert second.cached_blocks == second.total_blocks
    assert second.translated_path


def test_generate_invalidates_cache_when_target_language_changes(
    facade, rich_paper, stub_engine, tmp_path
):
    generate(facade, rich_paper, str(tmp_path), target_language="zh-CN")
    calls_after_first = len(stub_engine.calls)

    generate(facade, rich_paper, str(tmp_path), target_language="en")

    assert len(stub_engine.calls) > calls_after_first


def test_generate_invalidates_cache_when_engine_changes(
    facade, rich_paper, stub_engine, tmp_path
):
    generate(facade, rich_paper, str(tmp_path), engine="deepl")
    calls_after_first = len(stub_engine.calls)

    generate(facade, rich_paper, str(tmp_path), engine="deepl-alt")

    assert len(stub_engine.calls) > calls_after_first


def test_translation_status_reflects_cache(facade, rich_paper, tmp_path):
    before = facade.translation_status(
        path=rich_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )
    assert before.cached is False
    assert before.translated_path is None

    generate(facade, rich_paper, str(tmp_path))

    after = facade.translation_status(
        path=rich_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )
    assert after.cached is True
    assert after.translated_path


def test_generate_retries_only_unfinished_blocks(rich_paper, tmp_path):
    flaky = FlakyEngine("generalize")
    facade = CoreFacade(engine=flaky)

    first = generate(facade, rich_paper, str(tmp_path), concurrency=1)
    assert first.complete is False
    assert len(first.failures) == 1
    assert first.translated_path is None
    calls_after_first = len(flaky.calls)

    second = generate(facade, rich_paper, str(tmp_path), concurrency=1)

    new_calls = flaky.calls[calls_after_first:]
    assert len(new_calls) == 1
    assert "generalize" in new_calls[0]
    assert second.complete is True
    assert second.translated_path


def test_generate_requests_duplicate_text_once_and_replaces_every_block(
    facade, duplicate_paper, stub_engine, tmp_path
):
    result = generate(facade, duplicate_paper, str(tmp_path))

    assert result.complete is True
    duplicate_calls = [text for text in called_texts(stub_engine) if "duplicate world" in text]
    assert len(duplicate_calls) == 1
    document = fitz.open(result.translated_path)
    try:
        assert document[0].get_text().count("[zh-CN]") == 2
    finally:
        document.close()


def test_generate_clips_and_marks_when_text_cannot_fit(
    facade, tiny_paper, tmp_path
):
    result = generate(
        facade, tiny_paper, str(tmp_path), min_font_size=18.0, concurrency=1
    )

    assert result.complete is True
    assert result.clipped_blocks >= 1
    document = fitz.open(result.translated_path)
    try:
        assert document[0].get_drawings()
    finally:
        document.close()
