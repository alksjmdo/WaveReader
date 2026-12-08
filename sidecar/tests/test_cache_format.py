from pathlib import Path

from wavreader_sidecar import CoreFacade
from wavreader_sidecar.translate import BUILD_MARKER


def _generate(facade, paper, cache_root):
    return facade.generate_translation(
        path=paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=cache_root,
        key="test-key",
        source_language="en",
        concurrency=1,
    )


def test_generation_writes_build_marker(facade, text_paper, tmp_path):
    _generate(facade, text_paper, str(tmp_path))

    markers = list(Path(tmp_path).rglob(BUILD_MARKER))
    assert markers, "no build marker written"


def test_cache_without_marker_requests_a_rebuild(facade, text_paper, tmp_path):
    _generate(facade, text_paper, str(tmp_path))
    for marker in Path(tmp_path).rglob(BUILD_MARKER):
        marker.unlink()

    status = facade.translation_status(
        path=text_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )

    assert status.cached is False
    assert status.translated_path is None
    assert status.needs_rebuild is True


def test_current_cache_is_used_without_rebuild(facade, text_paper, tmp_path):
    _generate(facade, text_paper, str(tmp_path))

    status = facade.translation_status(
        path=text_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )

    assert status.cached is True
    assert status.translated_path
    assert status.needs_rebuild is False
