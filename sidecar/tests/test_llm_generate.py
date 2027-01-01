import json
import re
import threading
from pathlib import Path

import fitz
import pytest

from wavreader_sidecar import llm as llm_module
from wavreader_sidecar import CoreFacade
from wavreader_sidecar.cache import load_blocks, paper_id
from wavreader_sidecar.engines import StubEngine
from wavreader_sidecar.llm import LLMEngine
from wavreader_sidecar.rpc import handle_request

MODEL = "GPT-4o Mini"
BASE_URL = "https://api.example.com/v1"
ENGINE_ID = "llm@gpt-4o-mini@v1"

PARAGRAPHS = [
    "Alpha section introduces the attention mechanism and the transformer architecture used throughout this paper.",
    "Beta section explains in detail how attention mechanisms and transformer layers reuse weights across many tokens, improving translation consistency for academic papers, and also reviews multilingual evaluation protocols and benchmark design choices.",
    "Gamma section reports the experiments and summarizes the main findings for future research.",
    "Delta section discusses how attention weights change across layers and why the transformer scales well.",
    "Epsilon section compares the proposed approach against strong baselines on several datasets.",
    "Zeta section concludes the paper and outlines directions for follow-up work.",
]

TERMS = {"attention mechanism": "注意力机制", "transformer": "变换器"}


def chat_response(content: str):
    payload = {"choices": [{"message": {"content": content}}]}
    return 200, json.dumps(payload, ensure_ascii=False).encode("utf-8")


class FakeLLMTransport:
    def __init__(self, terms=None, translation="译文"):
        self.terms = TERMS if terms is None else terms
        self.translation = translation
        self.calls = []
        self._lock = threading.Lock()

    def __call__(self, method, url, headers, body):
        payload = json.loads(body)
        user = payload["messages"][1]["content"]
        with self._lock:
            self.calls.append(
                {
                    "method": method,
                    "url": url,
                    "headers": dict(headers),
                    "payload": payload,
                    "user": user,
                }
            )
        if user.startswith("[Paper Text]"):
            return chat_response(json.dumps(self.terms, ensure_ascii=False))
        return chat_response(self.translation)


@pytest.fixture(scope="session")
def llm_paper(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("llm-fixtures") / "llm_paper.pdf"
    doc = fitz.open()
    first = doc.new_page(width=595, height=842)
    first.insert_textbox(
        fitz.Rect(72, 60, 523, 140), PARAGRAPHS[0], fontsize=11, fontname="helv"
    )
    first.insert_textbox(
        fitz.Rect(72, 170, 523, 290), PARAGRAPHS[1], fontsize=11, fontname="helv"
    )
    first.insert_textbox(
        fitz.Rect(72, 320, 523, 400), PARAGRAPHS[2], fontsize=11, fontname="helv"
    )
    second = doc.new_page(width=595, height=842)
    second.insert_textbox(
        fitz.Rect(72, 60, 523, 140), PARAGRAPHS[3], fontsize=11, fontname="helv"
    )
    second.insert_textbox(
        fitz.Rect(72, 170, 523, 250), PARAGRAPHS[4], fontsize=11, fontname="helv"
    )
    second.insert_textbox(
        fitz.Rect(72, 280, 523, 360), PARAGRAPHS[5], fontsize=11, fontname="helv"
    )
    doc.save(str(path))
    doc.close()
    return str(path)


def make_facade(transport: FakeLLMTransport, key: str = "") -> CoreFacade:
    engine = LLMEngine(BASE_URL, MODEL, key=key, transport=transport)
    return CoreFacade(engine=engine)


def generate_llm(
    facade: CoreFacade,
    paper: str,
    cache_root: str,
    *,
    model: str = MODEL,
    key: str = "",
    **overrides,
):
    options = {
        "path": paper,
        "engine": "llm",
        "target_language": "zh-CN",
        "cache_root": cache_root,
        "key": key,
        "base_url": BASE_URL,
        "model": model,
        "source_language": "en",
        "concurrency": 1,
    }
    options.update(overrides)
    return facade.generate_translation(**options)


def translation_requests(transport: FakeLLMTransport):
    return [call for call in transport.calls if "[Target Text]" in call["user"]]


def target_text(user: str) -> str:
    return user.split("[Target Text]\n", 1)[1]


def context_section(user: str, label: str):
    match = re.search(rf"\[{label}\]\n(.*?)(?=\n\n\[|\Z)", user, re.S)
    return match.group(1) if match else None


def test_llm_generation_writes_blocks_and_ledger_under_identity(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport)

    result = generate_llm(facade, llm_paper, str(tmp_path))

    assert result.complete is True
    assert result.translated_path
    paper = paper_id(llm_paper)
    cache_dir = tmp_path / paper / ENGINE_ID / "zh-CN"
    assert result.translated_path == str(cache_dir / "translated.pdf")
    assert (cache_dir / "translated.pdf").exists()
    blocks = load_blocks(cache_dir / "blocks.json")
    assert len(blocks) == len(PARAGRAPHS)

    ledger_file = tmp_path / paper / "glossary" / ENGINE_ID / "zh-CN.json"
    assert ledger_file.exists()
    ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
    assert ledger == {"prompt_version": 1, "terms": TERMS}
    assert len(translation_requests(transport)) == len(PARAGRAPHS)


def test_llm_cache_status_and_export_find_existing_generation(
    llm_paper, tmp_path
):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    generated = generate_llm(facade, llm_paper, str(tmp_path))
    calls_after_generate = len(transport.calls)

    reopened = CoreFacade()
    status = reopened.translation_status(
        path=llm_paper,
        engine="llm",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        model=MODEL,
    )
    assert status.cached is True
    assert status.translated_path == generated.translated_path

    destination = tmp_path / "exported.pdf"
    exported = reopened.export_translation(
        path=llm_paper,
        destination=str(destination),
        engine="llm",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        model=MODEL,
    )
    assert exported == str(destination)
    assert destination.read_bytes() == Path(generated.translated_path).read_bytes()
    assert len(transport.calls) == calls_after_generate


def test_llm_block_requests_carry_ledger_and_neighbours(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport)

    generate_llm(facade, llm_paper, str(tmp_path))

    requests = translation_requests(transport)
    by_prefix = {target_text(call["user"])[:5]: call["user"] for call in requests}
    assert set(by_prefix) == {"Alpha", "Beta ", "Gamma", "Delta", "Epsil", "Zeta "}

    for user in by_prefix.values():
        assert "- attention mechanism => 注意力机制" in user
        assert "- transformer => 变换器" in user

    alpha = by_prefix["Alpha"]
    assert context_section(alpha, "Previous block") is None
    assert context_section(alpha, "Next block").startswith("Beta section")
    assert len(context_section(alpha, "Next block")) == 200
    assert PARAGRAPHS[1] not in alpha

    beta = by_prefix["Beta "]
    assert context_section(beta, "Previous block").startswith("Alpha section")
    assert context_section(beta, "Next block").startswith("Gamma section")

    gamma = by_prefix["Gamma"]
    assert context_section(gamma, "Previous block").startswith("Beta section")
    assert context_section(gamma, "Next block").startswith("Delta section")

    delta = by_prefix["Delta"]
    assert context_section(delta, "Previous block").startswith("Gamma section")
    assert context_section(delta, "Next block").startswith("Epsilon section")

    zeta = by_prefix["Zeta "]
    assert context_section(zeta, "Previous block").startswith("Epsilon section")
    assert context_section(zeta, "Next block") is None


def test_llm_generation_with_blank_key_omits_authorization_header(
    llm_paper, tmp_path
):
    transport = FakeLLMTransport()
    facade = make_facade(transport, key="")

    result = generate_llm(facade, llm_paper, str(tmp_path), key="")

    assert result.complete is True
    assert transport.calls
    assert all("Authorization" not in call["headers"] for call in transport.calls)


def test_llm_generation_with_key_sends_bearer_header(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport, key="secret")

    generate_llm(facade, llm_paper, str(tmp_path), key="secret")

    assert transport.calls
    assert all(
        call["headers"]["Authorization"] == "Bearer secret"
        for call in transport.calls
    )


def test_llm_generation_reports_extraction_progress_once(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    events = []

    generate_llm(
        facade,
        llm_paper,
        str(tmp_path),
        progress=lambda done, total, message: events.append(message),
    )

    extraction_index = next(
        index for index, message in enumerate(events) if message == "正在提取术语…"
    )
    translated_index = next(
        index for index, message in enumerate(events) if "已翻译" in message
    )
    assert extraction_index < translated_index
    assert sum(message == "正在提取术语…" for message in events) == 1


def test_llm_cached_run_reuses_blocks_and_ledger(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    generate_llm(facade, llm_paper, str(tmp_path))
    calls_after_first = len(transport.calls)

    events = []
    second = generate_llm(
        facade,
        llm_paper,
        str(tmp_path),
        progress=lambda done, total, message: events.append(message),
    )

    assert second.complete is True
    assert second.cached_blocks == second.total_blocks
    assert len(transport.calls) == calls_after_first
    assert "正在提取术语…" not in events


def test_changing_llm_model_uses_a_new_cache_identity(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    generate_llm(facade, llm_paper, str(tmp_path), model=MODEL)

    status_old = facade.translation_status(
        path=llm_paper,
        engine="llm",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        model=MODEL,
    )
    status_other = facade.translation_status(
        path=llm_paper,
        engine="llm",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        model="deepseek-v3",
    )
    assert status_old.cached is True
    assert status_other.cached is False

    calls_before = len(transport.calls)
    other = generate_llm(
        facade, llm_paper, str(tmp_path), model="deepseek-v3"
    )

    assert other.complete is True
    assert len(transport.calls) > calls_before
    paper = paper_id(llm_paper)
    assert (tmp_path / paper / "llm@deepseek-v3@v1" / "zh-CN" / "blocks.json").exists()
    assert (tmp_path / paper / "glossary" / "llm@deepseek-v3@v1" / "zh-CN.json").exists()


def test_bumping_prompt_version_changes_cache_identity(
    llm_paper, tmp_path, monkeypatch
):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    generate_llm(facade, llm_paper, str(tmp_path), model=MODEL)

    monkeypatch.setattr(llm_module, "PROMPT_VERSION", 2)
    status = facade.translation_status(
        path=llm_paper,
        engine="llm",
        target_language="zh-CN",
        cache_root=str(tmp_path),
        model=MODEL,
    )
    assert status.cached is False

    calls_before = len(transport.calls)
    bumped = generate_llm(facade, llm_paper, str(tmp_path), model=MODEL)

    assert bumped.complete is True
    assert len(transport.calls) > calls_before
    paper = paper_id(llm_paper)
    identity = "llm@gpt-4o-mini@v2"
    assert (tmp_path / paper / identity / "zh-CN" / "blocks.json").exists()
    ledger_file = tmp_path / paper / "glossary" / identity / "zh-CN.json"
    ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
    assert ledger["prompt_version"] == 2
    assert ledger["terms"] == TERMS


def test_rpc_llm_generation_status_and_export_pass_llm_settings(
    llm_paper, tmp_path
):
    transport = FakeLLMTransport()
    facade = make_facade(transport)
    events = []

    response = handle_request(
        facade,
        {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "generate_translation",
            "params": {
                "path": llm_paper,
                "engine": "llm",
                "target_language": "zh-CN",
                "cache_dir": str(tmp_path),
                "key": "",
                "base_url": BASE_URL,
                "model": MODEL,
                "source_language": "en",
                "concurrency": 1,
            },
        },
        notify=events.append,
    )

    assert response["result"]["complete"] is True
    assert any(event["message"] == "正在提取术语…" for event in events)
    paper = paper_id(llm_paper)
    assert (tmp_path / paper / ENGINE_ID / "zh-CN" / "blocks.json").exists()

    status_response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "translation_status",
            "params": {
                "path": llm_paper,
                "engine": "llm",
                "target_language": "zh-CN",
                "cache_dir": str(tmp_path),
                "model": MODEL,
            },
        },
    )
    assert status_response["result"]["cached"] is True
    assert ENGINE_ID in status_response["result"]["translated_path"]

    destination = tmp_path / "rpc-export.pdf"
    export_response = handle_request(
        CoreFacade(),
        {
            "jsonrpc": "2.0",
            "id": 22,
            "method": "export_translation",
            "params": {
                "path": llm_paper,
                "destination": str(destination),
                "engine": "llm",
                "target_language": "zh-CN",
                "cache_dir": str(tmp_path),
                "model": MODEL,
            },
        },
    )
    assert export_response["result"] == str(destination)
    assert destination.exists()


def test_llm_generation_reports_missing_base_url_or_model(llm_paper, tmp_path):
    facade = CoreFacade()

    with pytest.raises(llm_module.LLMError, match="Base URL"):
        facade.generate_translation(
            path=llm_paper,
            engine="llm",
            target_language="zh-CN",
            cache_root=str(tmp_path),
            key="",
            base_url="",
            model=MODEL,
            source_language="en",
        )

    with pytest.raises(llm_module.LLMError, match="模型"):
        facade.generate_translation(
            path=llm_paper,
            engine="llm",
            target_language="zh-CN",
            cache_root=str(tmp_path),
            key="",
            base_url=BASE_URL,
            model="",
            source_language="en",
        )


def test_llm_generation_leaves_deepl_cache_untouched(llm_paper, tmp_path):
    transport = FakeLLMTransport()
    generate_llm(make_facade(transport), llm_paper, str(tmp_path))

    status = CoreFacade().translation_status(
        path=llm_paper,
        engine="deepl",
        target_language="zh-CN",
        cache_root=str(tmp_path),
    )
    assert status.cached is False
    paper = paper_id(llm_paper)
    assert not (tmp_path / paper / "deepl" / "zh-CN").exists()


def test_llm_rpc_rejects_non_string_base_url_or_model(llm_paper, tmp_path):
    facade = CoreFacade(StubEngine())
    base_params = {
        "path": llm_paper,
        "engine": "llm",
        "target_language": "zh-CN",
        "cache_dir": str(tmp_path),
        "key": "",
    }

    for field, value in (("base_url", 5), ("model", 5)):
        response = handle_request(
            facade,
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "generate_translation",
                "params": {**base_params, "base_url": BASE_URL, "model": MODEL, field: value},
            },
        )
        assert response["error"]["code"] == -32602
