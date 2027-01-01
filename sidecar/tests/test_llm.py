import io
import json
import types
import urllib.error

import pytest

from wavreader_sidecar import llm as llm_module
from wavreader_sidecar.deepl import create_engine
from wavreader_sidecar.engines import ConnectionResult
from wavreader_sidecar.llm import (
    PROMPT_VERSION,
    LLMEngine,
    LLMError,
    clean_translation,
    llm_engine_id,
    model_slug,
)


def make_transport(responses):
    calls = []
    queue = list(responses)

    def transport(method, url, headers, body):
        calls.append({"method": method, "url": url, "headers": headers, "body": body})
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return transport, calls


def chat_response(content):
    payload = {"choices": [{"message": {"content": content}}]}
    return 200, json.dumps(payload).encode("utf-8")


@pytest.fixture
def fake_time(monkeypatch):
    recorded = []

    def sleep(seconds):
        recorded.append(seconds)

    monkeypatch.setattr(llm_module, "time", types.SimpleNamespace(sleep=sleep))
    return recorded


def test_translate_returns_cleaned_text_and_sends_expected_payload():
    transport, calls = make_transport([chat_response("  你好，世界  \n")])
    engine = LLMEngine(
        "https://api.example.com/v1",
        "gpt-4o-mini",
        key="secret",
        transport=transport,
    )

    result = engine.translate("Hello, world.", "zh-CN", "en")

    assert result == "你好，世界"
    assert len(calls) == 1
    call = calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://api.example.com/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer secret"
    assert call["headers"]["Content-Type"] == "application/json"
    payload = json.loads(call["body"])
    assert set(payload) == {"model", "messages"}
    assert payload["model"] == "gpt-4o-mini"
    assert [message["role"] for message in payload["messages"]] == ["system", "user"]
    system = payload["messages"][0]["content"]
    user = payload["messages"][1]["content"]
    assert "简体中文" in system
    assert "Simplified Chinese" in system
    assert user == "[Target Text]\nHello, world."


def test_translate_preserves_internal_layout_and_symbols_beyond_wrappers():
    raw = '"第一段 E = mc^2 [12]\n\n第二段 DOI: 10.1000/xyz"'
    transport, _ = make_transport([chat_response(raw)])
    engine = LLMEngine("https://api.example.com/v1", "gpt-4o-mini", transport=transport)

    result = engine.translate("First paragraph E = mc^2 [12]\n\nSecond paragraph.", "zh-CN", "en")

    assert result == "第一段 E = mc^2 [12]\n\n第二段 DOI: 10.1000/xyz"


def test_base_url_trailing_slash_is_not_doubled():
    transport, calls = make_transport([chat_response("你好")])
    engine = LLMEngine("https://api.example.com/v1/", "model", transport=transport)

    engine.translate("Hello", "zh-CN", "en")

    assert calls[0]["url"] == "https://api.example.com/v1/chat/completions"


@pytest.mark.parametrize("key", ["", "   "])
def test_blank_key_omits_authorization_header(key):
    transport, calls = make_transport([chat_response("你好")])
    engine = LLMEngine("https://api.example.com/v1", "model", key=key, transport=transport)

    engine.translate("Hello", "zh-CN", "en")

    assert "Authorization" not in calls[0]["headers"]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ('  "你好"  ', "你好"),
        ("'你好'", "你好"),
        ("“你好”", "你好"),
        ("```\n你好\n```", "你好"),
        ("```text\n第一段\n\n第二段\n```", "第一段\n\n第二段"),
        ("  你好\n世界  ", "你好\n世界"),
        ('"a" "b"', '"a" "b"'),
    ],
)
def test_clean_translation_strips_only_wrappers(raw, expected):
    assert clean_translation(raw) == expected


def test_translate_injects_ledger_and_context_before_target_text():
    transport, calls = make_transport([chat_response("译文")])

    def context(text):
        assert text == "The attention mechanism."
        return ("Previous source block.", "Next source block.")

    engine = LLMEngine(
        "https://api.example.com/v1",
        "model",
        transport=transport,
        ledger={"attention": "注意力机制", "transformer": "变换器"},
        context=context,
    )

    engine.translate("The attention mechanism.", "zh-CN", "en")

    user = json.loads(calls[0]["body"])["messages"][1]["content"]
    assert "- attention => 注意力机制" in user
    assert "- transformer => 变换器" in user
    assert "[Previous block]\nPrevious source block." in user
    assert "[Next block]\nNext source block." in user
    assert "[Target Text]\nThe attention mechanism." in user
    target_at = user.index("[Target Text]")
    assert user.index("[Previous block]") < target_at
    assert user.index("[Next block]") < target_at
    assert user.index("- attention => 注意力机制") < target_at


def test_translate_omits_missing_neighbour_blocks():
    transport, calls = make_transport([chat_response("译文")])
    engine = LLMEngine(
        "https://api.example.com/v1",
        "model",
        transport=transport,
        context=lambda text: ("Only previous.", None),
    )

    engine.translate("Hello", "zh-CN", "en")

    user = json.loads(calls[0]["body"])["messages"][1]["content"]
    assert "[Previous block]\nOnly previous." in user
    assert "[Next block]" not in user
    assert user.endswith("[Target Text]\nHello")


@pytest.mark.parametrize(
    "code, expected_name",
    [
        ("zh-CN", "简体中文"),
        ("zh-TW", "繁體中文"),
        ("en", "English"),
        ("ja", "日本語"),
        ("ko", "한국어"),
        ("fr", "Français"),
        ("de", "Deutsch"),
        ("es", "Español"),
        ("ru", "Русский"),
    ],
)
def test_system_prompt_names_every_supported_target_language(code, expected_name):
    transport, calls = make_transport([chat_response("译文")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    engine.translate("Hello", code, "en")

    system = json.loads(calls[0]["body"])["messages"][0]["content"]
    assert expected_name in system


def test_translate_rejects_unsupported_target_language_before_request():
    transport, calls = make_transport([])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Hello", "xx", "en")

    assert "目标语言" in str(excinfo.value)
    assert calls == []


def test_retries_twice_on_rate_limit_then_returns_translation(fake_time):
    transport, calls = make_transport([(429, b""), (429, b""), chat_response("好")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.translate("Good", "zh-CN", "en")

    assert result == "好"
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_retries_on_server_errors_then_returns_translation(fake_time):
    transport, calls = make_transport([(500, b""), (503, b""), chat_response("好")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.translate("Good", "zh-CN", "en")

    assert result == "好"
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_rate_limit_fails_after_two_retries(fake_time):
    transport, calls = make_transport([(429, b""), (429, b""), (429, b"")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "频繁" in str(excinfo.value)
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_server_error_fails_after_two_retries(fake_time):
    transport, calls = make_transport([(500, b""), (500, b""), (500, b"")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "暂时不可用" in str(excinfo.value)
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_network_error_retries_twice_then_reports_unreachable(fake_time):
    failure = urllib.error.URLError("no route to host")
    transport, calls = make_transport([failure, failure, failure])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "无法连接" in str(excinfo.value)
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_network_error_recovers_on_retry(fake_time):
    transport, calls = make_transport([urllib.error.URLError("reset"), chat_response("好")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.translate("Good", "zh-CN", "en")

    assert result == "好"
    assert len(calls) == 2
    assert fake_time == [1.0]


@pytest.mark.parametrize("header_name", ["Retry-After", "retry-after"])
def test_retry_after_header_overrides_exponential_backoff(header_name, fake_time):
    transport, calls = make_transport(
        [(429, b"", {header_name: "7"}), chat_response("好")]
    )
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.translate("Good", "zh-CN", "en")

    assert result == "好"
    assert len(calls) == 2
    assert fake_time == [7.0]


@pytest.mark.parametrize(
    "status, expected_fragment",
    [
        (400, "400"),
        (401, "密钥"),
        (403, "密钥"),
        (404, "模型"),
        (402, "额度"),
    ],
)
def test_client_errors_fail_after_one_attempt_with_chinese_message(
    status, expected_fragment, fake_time
):
    transport, calls = make_transport([(status, b'{"error": "failure"}')])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert expected_fragment in str(excinfo.value)
    assert len(calls) == 1
    assert fake_time == []


def test_timeout_retries_then_reports_timeout(fake_time):
    timeout = TimeoutError("timed out")
    transport, calls = make_transport([timeout, timeout, timeout])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "超时" in str(excinfo.value)
    assert len(calls) == 3
    assert fake_time == [1.0, 2.0]


def test_timeout_wrapped_in_url_error_is_classified_as_timeout(fake_time):
    failure = urllib.error.URLError(TimeoutError("timed out"))
    transport, _ = make_transport([failure, failure, failure])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "超时" in str(excinfo.value)


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"{}",
        b'{"choices": []}',
        b'{"choices": [{"message": {"content": null}}]}',
    ],
)
def test_malformed_response_raises_chinese_error(body):
    transport, calls = make_transport([(200, body)])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    with pytest.raises(LLMError) as excinfo:
        engine.translate("Good", "zh-CN", "en")

    assert "无法识别" in str(excinfo.value)
    assert len(calls) == 1


def test_connection_reports_success_and_model_responsiveness(fake_time):
    transport, calls = make_transport([chat_response("pong")])
    engine = LLMEngine("https://api.example.com/v1", "gpt-4o-mini", transport=transport)

    result = engine.test_connection()

    assert isinstance(result, ConnectionResult)
    assert result.ok is True
    assert "连接成功" in result.detail
    assert "gpt-4o-mini" in result.detail
    assert len(calls) == 1
    payload = json.loads(calls[0]["body"])
    assert set(payload) == {"model", "messages"}
    assert payload["messages"]


def test_connection_reports_classified_failure(fake_time):
    transport, calls = make_transport([(401, b"")])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.test_connection()

    assert result.ok is False
    assert "密钥" in result.detail
    assert len(calls) == 1


def test_connection_reports_unreachable_server(fake_time):
    failure = urllib.error.URLError("connection refused")
    transport, calls = make_transport([failure, failure, failure])
    engine = LLMEngine("https://api.example.com/v1", "model", transport=transport)

    result = engine.test_connection()

    assert result.ok is False
    assert "无法连接" in result.detail
    assert len(calls) == 3


def test_prompt_version_starts_at_one():
    assert PROMPT_VERSION == 1


def test_llm_engine_id_slugs_model_for_cache_path():
    assert llm_engine_id("deepseek-ai/DeepSeek-V3") == "llm@deepseek-ai-deepseek-v3@v1"


@pytest.mark.parametrize(
    "model, expected",
    [
        ("GPT-4o", "gpt-4o"),
        ("Qwen/Qwen2.5-7B-Instruct", "qwen-qwen2.5-7b-instruct"),
        ("  My  Model!!v2  ", "my-model-v2"),
        ("meta-llama/Llama_3.1-8B", "meta-llama-llama_3.1-8b"),
        ("A---B", "a-b"),
        ("", "model"),
        ("   ", "model"),
        ("///", "model"),
    ],
)
def test_model_slug_rules(model, expected):
    assert model_slug(model) == expected


def test_llm_engine_id_falls_back_to_model_slug():
    assert llm_engine_id("") == "llm@model@v1"
    assert llm_engine_id("  ///  ") == "llm@model@v1"


def test_create_engine_builds_llm_engine_for_valid_settings():
    engine = create_engine(
        "llm",
        "secret",
        base_url="https://api.example.com/v1",
        model="gpt-4o-mini",
    )

    assert isinstance(engine, LLMEngine)


def test_create_engine_llm_allows_blank_key_for_local_servers():
    engine = create_engine(
        "llm",
        "",
        base_url="http://localhost:11434/v1",
        model="llama3",
    )

    assert isinstance(engine, LLMEngine)


def test_create_engine_llm_reports_missing_base_url():
    with pytest.raises(LLMError) as excinfo:
        create_engine("llm", "secret", base_url="", model="gpt-4o-mini")

    message = str(excinfo.value)
    assert "LLM" in message
    assert "Base URL" in message
    assert "尚未支持" not in message


def test_create_engine_llm_reports_missing_model():
    with pytest.raises(LLMError) as excinfo:
        create_engine("llm", "secret", base_url="https://api.example.com/v1", model="  ")

    message = str(excinfo.value)
    assert "LLM" in message
    assert "模型" in message
    assert "尚未支持" not in message


def test_create_engine_llm_reports_both_missing_settings():
    with pytest.raises(LLMError) as excinfo:
        create_engine("llm", "secret")

    assert "尚未支持" not in str(excinfo.value)


def test_default_transport_uses_sixty_second_timeout(monkeypatch):
    seen = {}

    class FakeResponse:
        status = 200
        headers = {}

        def read(self):
            return b'{"ok": true}'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=None):
        seen["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(
        "wavreader_sidecar.llm.urllib.request.urlopen", fake_urlopen
    )

    result = llm_module.default_transport(
        "POST",
        "https://api.example.com/v1/chat/completions",
        {"Content-Type": "application/json"},
        b"{}",
    )

    assert seen["timeout"] == 60
    assert result[0] == 200


def test_default_transport_exposes_retry_after_on_http_error(monkeypatch):
    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(
            request.full_url,
            429,
            "Too Many Requests",
            {"Retry-After": "5"},
            io.BytesIO(b'{"error": "rate"}'),
        )

    monkeypatch.setattr(
        "wavreader_sidecar.llm.urllib.request.urlopen", fake_urlopen
    )

    status, body, headers = llm_module.default_transport(
        "POST",
        "https://api.example.com/v1/chat/completions",
        {"Content-Type": "application/json"},
        b"{}",
    )

    assert status == 429
    assert body == b'{"error": "rate"}'
    assert headers["Retry-After"] == "5"
