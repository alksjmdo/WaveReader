import json
import urllib.error
from pathlib import Path

import pytest

from wavreader_sidecar.llm import LLMEngine, PROMPT_VERSION
from wavreader_sidecar.terminology import (
    MAX_EXTRACTION_CHARS,
    MAX_TERMS,
    ensure_ledger,
    extract_ledger,
    ledger_path,
    load_ledger,
    save_ledger,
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


def make_engine(transport=None, key="secret"):
    return LLMEngine(
        "https://api.example.com/v1",
        "gpt-4o-mini",
        key=key,
        transport=transport,
    )


def five_blocks():
    return [
        "The attention mechanism is central to the transformer.",
        "We compare the transformer against recurrent baselines.",
        "Attention weights are visualised for each layer.",
        "The transformer scales with dataset size.",
        "Our attention analysis confirms the hypothesis.",
    ]


def term_mapping(count):
    return {f"term {index:02d}": f"术语 {index:02d}" for index in range(count)}


def test_ledger_path_places_file_under_paper_glossary_engine(tmp_path):
    path = ledger_path(
        str(tmp_path), "paper-id", "llm@gpt-4o-mini@v1", "zh-CN"
    )

    assert path == (
        tmp_path / "paper-id" / "glossary" / "llm@gpt-4o-mini@v1" / "zh-CN.json"
    )


def test_save_and_load_ledger_round_trip(tmp_path):
    path = ledger_path(str(tmp_path), "paper-id", "llm@model@v1", "ja")
    terms = {"attention mechanism": "アテンション機構", "transformer": "トランスフォーマー"}

    save_ledger(path, PROMPT_VERSION, terms)

    assert load_ledger(path) == terms
    stored = json.loads(Path(path).read_text(encoding="utf-8"))
    assert stored == {"prompt_version": PROMPT_VERSION, "terms": terms}


def test_load_ledger_ignores_unknown_fields(tmp_path):
    path = tmp_path / "zh-CN.json"
    path.write_text(
        json.dumps(
            {
                "prompt_version": 1,
                "terms": {"attention": "注意力机制"},
                "notes": "hand edit",
                "updated_at": "2026-01-01",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    assert load_ledger(path) == {"attention": "注意力机制"}


def test_load_ledger_returns_none_when_missing_or_unparseable(tmp_path):
    missing = tmp_path / "missing.json"
    broken = tmp_path / "broken.json"
    broken.write_text("not json", encoding="utf-8")

    assert load_ledger(missing) is None
    assert load_ledger(broken) is None


def test_load_ledger_treats_missing_terms_field_as_empty(tmp_path):
    path = tmp_path / "zh-CN.json"
    path.write_text(json.dumps({"prompt_version": 1}), encoding="utf-8")

    assert load_ledger(path) == {}


def test_extract_ledger_parses_plain_json_and_sends_chat_request():
    transport, calls = make_transport(
        [chat_response('{"attention mechanism": "注意力机制"}')]
    )
    engine = make_engine()

    result = extract_ledger(
        "The attention mechanism matters.", engine, "zh-CN", transport=transport
    )

    assert result == {"attention mechanism": "注意力机制"}
    assert len(calls) == 1
    call = calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://api.example.com/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer secret"
    payload = json.loads(call["body"])
    assert set(payload) == {"model", "messages"}
    assert payload["model"] == "gpt-4o-mini"
    assert [message["role"] for message in payload["messages"]] == ["system", "user"]
    system = payload["messages"][0]["content"]
    user = payload["messages"][1]["content"]
    assert "json" in system.lower()
    assert "Simplified Chinese" in system
    assert "The attention mechanism matters." in user


def test_extract_ledger_parses_fenced_json_with_prose():
    transport, _ = make_transport(
        [
            chat_response(
                'Here is the ledger:\n```json\n{"transformer": "变换器"}\n```\nDone.'
            )
        ]
    )

    result = extract_ledger("Transformer text", make_engine(), "zh-CN", transport=transport)

    assert result == {"transformer": "变换器"}


def test_extract_ledger_parses_fenced_json_without_language_tag():
    transport, _ = make_transport(
        [chat_response('```\n{"transformer": "变换器"}\n```')]
    )

    result = extract_ledger("Transformer text", make_engine(), "zh-CN", transport=transport)

    assert result == {"transformer": "变换器"}


@pytest.mark.parametrize(
    "content",
    ["I cannot help with that.", "not json", "", '{"unterminated": "x"'],
)
def test_extract_ledger_returns_none_on_unparseable_output(content):
    transport, calls = make_transport([chat_response(content)])

    result = extract_ledger(
        "Some text", make_engine(), "zh-CN", transport=transport
    )

    assert result is None
    assert len(calls) == 1


def test_extract_ledger_truncates_to_forty_terms_in_model_order():
    terms = term_mapping(45)
    transport, _ = make_transport([chat_response(json.dumps(terms, ensure_ascii=False))])

    result = extract_ledger("Long paper", make_engine(), "zh-CN", transport=transport)

    assert result is not None
    assert len(result) == MAX_TERMS == 40
    assert list(result) == list(terms)[:40]
    assert list(result)[0] == "term 00"
    assert list(result)[-1] == "term 39"


def test_extract_ledger_retries_once_on_http_failure():
    transport, calls = make_transport(
        [(500, b""), chat_response('{"attention": "注意力机制"}')]
    )

    result = extract_ledger("Text", make_engine(), "zh-CN", transport=transport)

    assert result == {"attention": "注意力机制"}
    assert len(calls) == 2


def test_extract_ledger_retries_once_on_network_failure():
    transport, calls = make_transport(
        [urllib.error.URLError("reset"), chat_response('{"attention": "注意力机制"}')]
    )

    result = extract_ledger("Text", make_engine(), "zh-CN", transport=transport)

    assert result == {"attention": "注意力机制"}
    assert len(calls) == 2


def test_extract_ledger_returns_none_after_second_failure():
    transport, calls = make_transport([(500, b""), (503, b"")])

    result = extract_ledger("Text", make_engine(), "zh-CN", transport=transport)

    assert result is None
    assert len(calls) == 2


def test_extract_ledger_omits_authorization_for_blank_key():
    transport, calls = make_transport([chat_response('{"attention": "注意力机制"}')])

    extract_ledger("Text", make_engine(key=""), "zh-CN", transport=transport)

    assert "Authorization" not in calls[0]["headers"]


def test_extract_ledger_uses_engine_transport_when_none_passed():
    transport, calls = make_transport([chat_response('{"attention": "注意力机制"}')])
    engine = make_engine(transport=transport)

    result = extract_ledger("Text", engine, "zh-CN")

    assert result == {"attention": "注意力机制"}
    assert len(calls) == 1


def test_extract_ledger_returns_none_for_unsupported_target_language():
    transport, calls = make_transport([])

    result = extract_ledger("Text", make_engine(), "xx", transport=transport)

    assert result is None
    assert calls == []


def test_ensure_ledger_skips_fewer_than_five_blocks(tmp_path):
    transport, calls = make_transport([chat_response('{"attention": "注意力机制"}')])
    engine = make_engine(transport=transport)
    blocks = five_blocks()[:4]
    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        blocks,
        engine,
    )

    assert result == {}
    assert calls == []
    assert not path.exists()


def test_ensure_ledger_reuses_cached_file_without_network_call(tmp_path):
    transport, calls = make_transport([chat_response('{"attention": "不该被调用"}')])
    engine = make_engine(transport=transport)
    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    save_ledger(path, PROMPT_VERSION, {"attention": "注意力机制"})

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    assert result == {"attention": "注意力机制"}
    assert calls == []


def test_ensure_ledger_reuses_empty_cached_file_without_network_call(tmp_path):
    transport, calls = make_transport([chat_response('{"attention": "不该被调用"}')])
    engine = make_engine(transport=transport)
    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    save_ledger(path, PROMPT_VERSION, {})

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    assert result == {}
    assert calls == []


def test_ensure_ledger_extracts_caps_at_forty_and_saves(tmp_path):
    terms = term_mapping(45)
    transport, calls = make_transport([chat_response(json.dumps(terms, ensure_ascii=False))])
    engine = make_engine(transport=transport)

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    assert len(calls) == 1
    assert len(result) == 40
    assert list(result) == list(terms)[:40]
    assert load_ledger(path) == result
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["prompt_version"] == PROMPT_VERSION
    assert stored["terms"] == result


def test_ensure_ledger_writes_empty_ledger_after_retry_failure(tmp_path):
    transport, calls = make_transport(
        [urllib.error.URLError("offline"), urllib.error.URLError("offline")]
    )
    engine = make_engine(transport=transport)

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    assert result == {}
    assert len(calls) == 2
    assert load_ledger(path) == {}
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "prompt_version": PROMPT_VERSION,
        "terms": {},
    }


def test_ensure_ledger_writes_empty_ledger_for_unparseable_output(tmp_path):
    transport, calls = make_transport([chat_response("no json here")])
    engine = make_engine(transport=transport)

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    assert result == {}
    assert len(calls) == 1
    assert load_ledger(path) == {}


def test_ensure_ledger_writes_empty_ledger_for_empty_model_object(tmp_path):
    transport, calls = make_transport([chat_response("{}")])
    engine = make_engine(transport=transport)

    result = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=transport,
    )

    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    assert result == {}
    assert len(calls) == 1
    assert load_ledger(path) == {}


def test_ensure_ledger_honours_hand_edited_terms_in_injected_prompt(tmp_path):
    extract_transport, extract_calls = make_transport(
        [chat_response('{"attention": "不应使用"}')]
    )
    engine = make_engine(transport=extract_transport)
    path = ledger_path(str(tmp_path), "paper", "llm@gpt-4o-mini@v1", "zh-CN")
    save_ledger(path, PROMPT_VERSION, {"attention": "注意力机制"})
    edited = json.loads(path.read_text(encoding="utf-8"))
    edited["terms"] = {"attention": "注意机制"}
    path.write_text(json.dumps(edited, ensure_ascii=False), encoding="utf-8")

    terms = ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        five_blocks(),
        engine,
        transport=extract_transport,
    )

    assert terms == {"attention": "注意机制"}
    assert extract_calls == []
    assert load_ledger(path) == {"attention": "注意机制"}

    translate_transport, translate_calls = make_transport([chat_response("译文")])
    translate_engine = LLMEngine(
        "https://api.example.com/v1",
        "gpt-4o-mini",
        key="secret",
        transport=translate_transport,
        ledger=terms,
    )
    translate_engine.translate("The attention mechanism.", "zh-CN", "en")
    user = json.loads(translate_calls[0]["body"])["messages"][1]["content"]
    assert "- attention => 注意机制" in user
    assert "- attention => 注意力机制" not in user


def test_extraction_text_caps_length_and_prefers_earlier_blocks(tmp_path):
    blocks = [
        "EARLY-0 " + ("a" * 4000),
        "EARLY-1 " + ("b" * 4000),
        "EARLY-2 " + ("c" * 4000),
        "EARLY-3 " + ("d" * 4000),
        "LATE-4 " + ("e" * 4000),
    ]
    transport, calls = make_transport([chat_response('{"term": "术语"}')])
    engine = make_engine(transport=transport)

    ensure_ledger(
        str(tmp_path),
        "paper",
        "llm@gpt-4o-mini@v1",
        "zh-CN",
        blocks,
        engine,
        transport=transport,
    )

    payload = json.loads(calls[0]["body"])
    user = payload["messages"][1]["content"]
    sent_text = user.split("[Paper Text]\n", 1)[1]
    assert len(sent_text) <= MAX_EXTRACTION_CHARS == 8000
    assert "EARLY-0" in sent_text
    assert "EARLY-1" in sent_text
    assert "LATE-4" not in sent_text
