from pathlib import Path

import pytest

from wavreader_sidecar import CoreFacade
from wavreader_sidecar.paper import PaperError
from wavreader_sidecar.rpc import handle_request


def generate(facade: CoreFacade, paper: str, cache_root: str, target: str = "zh-CN"):
    return facade.generate_translation(
        path=paper,
        engine="deepl",
        target_language=target,
        cache_root=cache_root,
        key="test-key",
        source_language="en",
        concurrency=1,
    )


def export(facade: CoreFacade, paper: str, destination: str, cache_root: str, **overrides):
    options = {
        "path": paper,
        "destination": destination,
        "engine": "deepl",
        "target_language": "zh-CN",
        "cache_root": cache_root,
    }
    options.update(overrides)
    return facade.export_translation(**options)


def test_export_writes_the_cached_translation_to_the_chosen_path(
    facade, text_paper, tmp_path
):
    result = generate(facade, text_paper, str(tmp_path))
    assert result.complete and result.translated_path
    destination = tmp_path / "exported.pdf"

    exported = export(facade, text_paper, str(destination), str(tmp_path))

    assert exported == str(destination)
    assert destination.read_bytes() == Path(result.translated_path).read_bytes()


def test_export_prefers_the_explicit_on_screen_translation(
    facade, text_paper, tmp_path
):
    result = generate(facade, text_paper, str(tmp_path))
    destination = tmp_path / "screen.pdf"

    exported = export(
        facade,
        text_paper,
        str(destination),
        str(tmp_path),
        target_language="ja",
        translated_path=result.translated_path,
    )

    assert exported == str(destination)
    assert destination.read_bytes() == Path(result.translated_path).read_bytes()


def test_export_without_any_translation_reports_a_clear_error(
    facade, text_paper, tmp_path
):
    with pytest.raises(PaperError, match="尚无"):
        export(facade, text_paper, str(tmp_path / "none.pdf"), str(tmp_path))


def test_export_reports_a_clear_error_when_the_destination_is_unwritable(
    facade, text_paper, tmp_path
):
    generate(facade, text_paper, str(tmp_path))
    destination = tmp_path / "missing-folder" / "exported.pdf"

    with pytest.raises(PaperError, match="无法写入文件"):
        export(facade, text_paper, str(destination), str(tmp_path))


def test_rpc_export_translation_returns_the_destination(facade, text_paper, tmp_path):
    generate(facade, text_paper, str(tmp_path))
    destination = tmp_path / "rpc.pdf"

    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "export_translation",
            "params": {
                "path": text_paper,
                "destination": str(destination),
                "engine": "deepl",
                "target_language": "zh-CN",
                "cache_dir": str(tmp_path),
            },
        },
    )

    assert response["result"] == str(destination)
    assert destination.exists()
