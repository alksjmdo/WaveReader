import wavreader_sidecar.facade as facade_module
from wavreader_sidecar import CoreFacade
from wavreader_sidecar.engines import StubEngine
from wavreader_sidecar.rpc import handle_request


def test_rpc_open_paper_returns_serializable_result(text_paper):
    facade = CoreFacade(StubEngine())

    response = handle_request(
        facade,
        {"jsonrpc": "2.0", "id": 1, "method": "open_paper", "params": {"path": text_paper}},
    )

    assert response["id"] == 1
    assert response["result"]["page_count"] == 2
    assert [page["text_block_count"] for page in response["result"]["pages"]] == [2, 1]


def test_rpc_test_connection_returns_connection_result(facade):
    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "test_connection",
            "params": {"engine": "deepl", "key": "secret"},
        },
    )

    assert response["result"] == {"ok": True, "detail": "stub 连接正常"}


def test_rpc_generate_translation_emits_progress(facade, rich_paper, tmp_path):
    events = []

    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "generate_translation",
            "params": {
                "path": rich_paper,
                "engine": "deepl",
                "target_language": "zh-CN",
                "cache_dir": str(tmp_path),
                "key": "secret",
                "source_language": "en",
                "concurrency": 1,
            },
        },
        notify=events.append,
    )

    assert response["result"]["complete"] is True
    assert events
    assert events[-1]["done"] == events[-1]["total"]


def test_rpc_ensure_argos_model_returns_version(facade, fake_argos_model):
    events = []
    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "ensure_argos_model",
            "params": {"archive": "unused.argosmodel", "model_dir": fake_argos_model},
        },
        notify=events.append,
    )

    assert response["result"]["version"] == "1.9"
    assert response["result"]["path"] == fake_argos_model
    assert any("准备离线模型" in event["message"] for event in events)
    assert any("就绪" in event["message"] for event in events)


def test_rpc_argos_connection_reports_model_version(fake_argos_model):
    response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "test_connection",
            "params": {"engine": "argos", "key": "", "model_dir": fake_argos_model},
        },
    )

    assert response["result"]["ok"] is True
    assert "1.9" in response["result"]["detail"]


def test_rpc_llm_connection_passes_unsaved_settings(monkeypatch):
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

    response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 13,
            "method": "test_connection",
            "params": {
                "engine": "llm",
                "key": "",
                "base_url": "http://localhost:11434/v1",
                "model": "llama3",
            },
        },
    )

    assert response["result"]["ok"] is True
    assert captured == {
        "name": "llm",
        "key": "",
        "model_dir": None,
        "base_url": "http://localhost:11434/v1",
        "model": "llama3",
    }


def test_rpc_llm_connection_reports_missing_base_url():
    response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 14,
            "method": "test_connection",
            "params": {
                "engine": "llm",
                "key": "",
                "base_url": "",
                "model": "gpt-4o-mini",
            },
        },
    )

    assert response["result"]["ok"] is False
    assert "Base URL" in response["result"]["detail"]


def test_rpc_connection_rejects_non_string_base_url():
    response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 15,
            "method": "test_connection",
            "params": {"engine": "llm", "key": "", "base_url": 5, "model": "m"},
        },
    )

    assert response["error"]["code"] == -32602


def test_rpc_unknown_method_reports_error(facade):
    response = handle_request(
        facade, {"jsonrpc": "2.0", "id": 7, "method": "does_not_exist", "params": {}}
    )

    assert response["id"] == 7
    assert response["error"]["code"] == -32601


def test_rpc_missing_file_reports_error(facade, tmp_path):
    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 8,
            "method": "open_paper",
            "params": {"path": str(tmp_path / "missing.pdf")},
        },
    )

    assert response["error"]["code"] == -32000
