import wavreader_sidecar.facade as facade_module
from wavreader_sidecar import CoreFacade
from wavreader_sidecar.engines import StubEngine


def test_test_connection_uses_injected_engine(stub_engine):
    facade = CoreFacade(engine=stub_engine)

    result = facade.test_connection("deepl", "ignored")

    assert result.ok is True
    assert stub_engine.connection_checks == 1


def test_test_connection_reports_missing_key():
    facade = CoreFacade()

    result = facade.test_connection("deepl", "")

    assert result.ok is False
    assert "密钥" in result.detail


def test_llm_connection_uses_unsaved_base_url_model_and_key(monkeypatch):
    captured = {}

    def fake_create_engine(name, key="", model_dir=None, base_url="", model=""):
        captured.update(
            name=name,
            key=key,
            model_dir=model_dir,
            base_url=base_url,
            model=model,
        )
        return StubEngine()

    monkeypatch.setattr(facade_module, "create_engine", fake_create_engine)
    facade = CoreFacade()

    result = facade.test_connection(
        "llm",
        "form-key",
        base_url="https://form.example/v1",
        model="form-model",
    )

    assert result.ok is True
    assert captured == {
        "name": "llm",
        "key": "form-key",
        "model_dir": None,
        "base_url": "https://form.example/v1",
        "model": "form-model",
    }


def test_llm_connection_allows_blank_key_for_local_servers(monkeypatch):
    captured = {}

    def fake_create_engine(name, key="", model_dir=None, base_url="", model=""):
        captured.update(key=key, base_url=base_url, model=model)
        return StubEngine()

    monkeypatch.setattr(facade_module, "create_engine", fake_create_engine)
    facade = CoreFacade()

    result = facade.test_connection(
        "llm",
        "",
        base_url="http://localhost:11434/v1",
        model="llama3",
    )

    assert result.ok is True
    assert captured["key"] == ""


def test_llm_connection_reports_missing_base_url():
    facade = CoreFacade()

    result = facade.test_connection("llm", "key", model="gpt-4o-mini")

    assert result.ok is False
    assert "Base URL" in result.detail
    assert "尚未支持" not in result.detail


def test_llm_connection_reports_missing_model():
    facade = CoreFacade()

    result = facade.test_connection(
        "llm", "key", base_url="https://api.example.com/v1"
    )

    assert result.ok is False
    assert "模型" in result.detail
