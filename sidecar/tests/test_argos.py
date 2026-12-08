import os
import sys
import types

import pytest

from wavreader_sidecar.argos import ArgosEngine, postprocess_text, split_sentences
from wavreader_sidecar.argos_model import ArgosError

REAL_MODEL_DIR = os.environ.get("WAVREADER_ARGOS_MODEL_DIR")


def test_connection_reports_bundled_model(tmp_path):
    model = tmp_path / "1.9"
    (model / "model").mkdir(parents=True)
    (model / "metadata.json").write_text(
        '{"package_version":"1.9","from_code":"en","to_code":"zh"}', encoding="utf-8"
    )
    (model / "model" / "config.json").write_text("{}", encoding="utf-8")
    (model / "model" / "model.bin").write_bytes(b"bin")
    (model / "model" / "shared_vocabulary.json").write_text("{}", encoding="utf-8")
    (model / "sentencepiece.model").write_bytes(b"sp")

    result = ArgosEngine(str(model)).test_connection()

    assert result.ok is True
    assert "1.9" in result.detail
    assert "en" in result.detail and "zh" in result.detail


def test_connection_reports_missing_model(tmp_path):
    result = ArgosEngine(str(tmp_path / "missing")).test_connection()

    assert result.ok is False
    assert "离线模型" in result.detail


def test_split_sentences_keeps_abbreviations_and_decimal_points():
    text = (
        "We use e.g. attention. Dr. Smith agrees! Does it work? "
        "Yes; done. See Fig. 2 for details."
    )

    assert split_sentences(text) == [
        "We use e.g. attention.",
        "Dr. Smith agrees!",
        "Does it work?",
        "Yes;",
        "done.",
        "See Fig. 2 for details.",
    ]


def test_split_sentences_joins_wrapped_lines():
    assert split_sentences("A sentence that wraps\nacross lines. Next one.") == [
        "A sentence that wraps across lines.",
        "Next one.",
    ]


def test_split_sentences_handles_empty_text():
    assert split_sentences("   ") == []


def test_postprocess_removes_stray_spaces_and_collapses_punctuation():
    assert postprocess_text("你好 ， 世界 ！！ 再见。。 好") == "你好，世界！再见。好"


def test_translate_with_fake_translator_splits_and_joins_without_spaces():
    calls = []

    def fake(sentence: str) -> str:
        calls.append(sentence)
        return "译文" + sentence.replace(".", "。").replace("!", "！")

    engine = ArgosEngine("/unused", translator=fake)

    result = engine.translate("One. Two!", "zh-CN", "en")

    assert calls == ["One.", "Two!"]
    assert result == "译文One。译文Two！"


def test_translate_rejects_non_english_source():
    engine = ArgosEngine("/unused", translator=lambda sentence: sentence)

    with pytest.raises(ArgosError) as excinfo:
        engine.translate("Bonjour le monde.", "zh-CN", "fr")

    assert "英文" in str(excinfo.value)


def test_translate_rejects_unsupported_target_language():
    engine = ArgosEngine("/unused", translator=lambda sentence: sentence)

    with pytest.raises(ArgosError) as excinfo:
        engine.translate("Hello.", "ja", "en")

    assert "简体中文" in str(excinfo.value)


def test_translate_missing_model_without_fake_translator_reports_error(tmp_path):
    engine = ArgosEngine(str(tmp_path / "missing"))

    with pytest.raises(ArgosError) as excinfo:
        engine.translate("Hello.", "zh-CN", "en")

    assert "离线模型" in str(excinfo.value)


def test_translate_model_load_failure_reports_chinese_error(
    fake_argos_model, monkeypatch
):
    def boom(*args, **kwargs):
        raise RuntimeError("invalid model")

    monkeypatch.setitem(
        sys.modules,
        "ctranslate2",
        types.SimpleNamespace(Translator=boom),
    )
    monkeypatch.setitem(
        sys.modules,
        "sentencepiece",
        types.SimpleNamespace(SentencePieceProcessor=lambda **kwargs: object()),
    )

    engine = ArgosEngine(fake_argos_model)

    with pytest.raises(ArgosError) as excinfo:
        engine.translate("Hello.", "zh-CN", "en")

    assert "离线模型加载失败" in str(excinfo.value)


@pytest.mark.skipif(not REAL_MODEL_DIR, reason="WAVREADER_ARGOS_MODEL_DIR not set")
def test_real_model_translates_english_to_chinese():
    engine = ArgosEngine(REAL_MODEL_DIR)

    result = engine.translate(
        "The transformer architecture relies entirely on attention mechanisms. "
        "It removes recurrence and scales to large datasets.",
        "zh-CN",
        "en",
    )

    assert any("\u4e00" <= char <= "\u9fff" for char in result)
    assert " ，" not in result
    assert " 。" not in result
