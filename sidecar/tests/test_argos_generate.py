import threading
import time

import pytest

from pathlib import Path

from wavreader_sidecar import CoreFacade
from wavreader_sidecar.argos_model import ArgosError, cache_identity
from wavreader_sidecar.cache import cache_dir
from wavreader_sidecar.cache import paper_id
from wavreader_sidecar.paper import PaperError


class ConcurrencyProbe:
    def __init__(self) -> None:
        self.active = 0
        self.max_active = 0
        self.calls = []
        self._lock = threading.Lock()

    def test_connection(self):
        raise AssertionError("not used")

    def translate(self, text, target_language, source_language):
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.calls.append(text)
        time.sleep(0.02)
        with self._lock:
            self.active -= 1
        return "译文"


def generate_argos(facade, paper, cache_root, model_dir, **overrides):
    options = {
        "path": paper,
        "engine": "argos",
        "target_language": "zh-CN",
        "cache_root": cache_root,
        "key": "",
        "source_language": "en",
        "argos_model_dir": model_dir,
    }
    options.update(overrides)
    return facade.generate_translation(**options)


def test_argos_generation_uses_model_versioned_cache(facade, rich_paper, tmp_path, fake_argos_model):
    result = generate_argos(facade, rich_paper, str(tmp_path), fake_argos_model)

    identity = cache_identity("1.9")
    assert result.complete is True
    assert result.translated_path
    assert identity in result.translated_path
    expected_dir = cache_dir(str(tmp_path), paper_id(rich_paper), identity, "zh-CN")
    assert (expected_dir / "translated.pdf").exists()

    status = facade.translation_status(
        path=rich_paper,
        engine="argos",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        argos_model_dir=fake_argos_model,
    )
    assert status.cached is True
    assert identity in status.translated_path


def test_argos_does_not_touch_deepl_cache(facade, rich_paper, tmp_path, fake_argos_model):
    facade.generate_translation(
        path=rich_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        key="secret",
        source_language="en",
    )
    generate_argos(facade, rich_paper, str(tmp_path), fake_argos_model)

    deepl = facade.translation_status(
        path=rich_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )
    assert deepl.cached is True
    deepl_dir = cache_dir(str(tmp_path), paper_id(rich_paper), "deepl", "zh-CN")
    assert deepl.translated_path == str(deepl_dir / "translated.pdf")


def test_argos_rejects_non_english_source_before_translating(
    facade, rich_paper, tmp_path, fake_argos_model
):
    with pytest.raises(PaperError) as excinfo:
        generate_argos(
            facade,
            rich_paper,
            str(tmp_path),
            fake_argos_model,
            source_language="zh-cn",
        )

    assert "英文" in str(excinfo.value)
    assert facade._engine.calls == []


def test_argos_rejects_unsupported_target_language(facade, rich_paper, tmp_path, fake_argos_model):
    with pytest.raises(PaperError) as excinfo:
        generate_argos(
            facade,
            rich_paper,
            str(tmp_path),
            fake_argos_model,
            target_language="ja",
        )

    assert "简体中文" in str(excinfo.value)
    assert facade._engine.calls == []


def test_argos_serializes_engine_calls(rich_paper, tmp_path, fake_argos_model):
    probe = ConcurrencyProbe()
    facade = CoreFacade(engine=probe)

    result = generate_argos(facade, rich_paper, str(tmp_path), fake_argos_model)

    assert result.complete is True
    assert probe.max_active == 1


def test_argos_reports_model_preparation_progress(facade, rich_paper, tmp_path, fake_argos_model):
    events = []

    generate_argos(
        facade,
        rich_paper,
        str(tmp_path),
        fake_argos_model,
        progress=lambda done, total, message: events.append(message),
    )

    assert any("准备离线模型" in message for message in events)
    assert any("就绪" in message for message in events)


def test_status_without_model_directory_is_not_cached(facade, rich_paper, tmp_path):
    status = facade.translation_status(
        path=rich_paper,
        engine="argos",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )

    assert status.cached is False
    assert status.translated_path is None


def test_status_with_corrupt_model_surfaces_error(facade, rich_paper, tmp_path, fake_argos_model):
    metadata = Path(fake_argos_model) / "metadata.json"
    metadata.write_text(
        '{"package_version":"2.0","from_code":"en","to_code":"zh"}', encoding="utf-8"
    )

    with pytest.raises(ArgosError):
        facade.translation_status(
            path=rich_paper,
            engine="argos",
            target_language="zh-CN",
            cache_root=str(tmp_path),
            argos_model_dir=fake_argos_model,
        )
