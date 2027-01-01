# 03: Wire LLM generation, cache identity, and Rust commands

**What to build:** Generation, cache status, and export honour the LLM engine end-to-end: derive the `llm@<slug>@vN` cache identity, build the ledger and neighbour context, and pass the model/key through Rust.

**Blocked by:** 01, 02

**Status:** resolved

## Context

- Today the cache identity is the engine name except for Argos (`argos-en-zh@1.9`). For LLM the sidecar must compute `llm@<slug>@v<PROMPT_VERSION>` from the model and use it for `generate_translation`, `translation_status`, and `export_translation` alike, so reopening a Paper finds the cache.
- `TranslationEngine.translate` stays `(text, target_language, source_language)`; the LLM engine is constructed with the ledger and a context provider backed by the ordered translatable blocks (previous and next block source text, each truncated to 200 chars, wrapping across pages).
- LLM concurrency stays the existing default 4; the progress channel shows `正在提取术语…` before translation when extraction runs.
- Rust (`lib.rs`): `generate_translation` currently sends the DeepL key only for `deepl`; it must send the LLM key (may be empty), `llm_base_url`, and `llm_model` for `llm`. `translated_cache_status` and `export_translated_paper` must pass the model for `llm`.
- `save_settings` / `get_settings` must round-trip the new fields; `test_engine_connection` must accept unsaved `base_url` and `model` values for `llm`.
- `sidecar/tests/test_test_connection.py` currently asserts the reserved-LLM message; update it.

## Deliverable

- `facade.py` / `translate.py`: accept `model` (and optional base URL/key) for LLM; compute the cache engine id; build the ledger and neighbour context; report progress; no change to DeepL/Argos paths.
- `rpc.py`: extend the request schemas for the new fields.
- `src-tauri/src/lib.rs`: pass `llm_key`, `llm_base_url`, `llm_model` where needed; keep the DeepL key requirement only for `deepl`.
- Python tests: fake LLM engine receives the ledger and neighbour context; cache paths for status/export/generate match the `llm@<slug>@vN` identity; LEDs across runs reuse cached blocks; changing model or `PROMPT_VERSION` changes the identity.

## Acceptance

- [x] A fake-LLM generation writes blocks under `<cache_root>/<paper_id>/llm@<slug>@v1/<target>/blocks.json` and the ledger under `.../glossary/llm@<slug>@v1/<target>.json`.
- [x] Reopening the Paper shows the cache hit via `translated_cache_status`; export works without regenerating.
- [x] Each block request carries the ledger terms and the previous/next source blocks.
- [x] Generation with a blank key sends no `Authorization` header.
- [x] DeepL and Argos generation, cache, and export paths are unchanged (existing tests keep passing).

## Comments

- Worker 完成（commit `927cac6`），`scripts/check.ps1` 全通过（vitest 19、cargo test 24、pytest 201 passed/1 skipped）。
- 两轴 review：Standards OK with notes（P2：`llm` 字面量在 translate/lib.rs 散落；`_llm_engine_with_context` 用 isinstance 判定；`_argos_cache_key` 分支不可达；rpc 校验两套风格；测试硬编码缓存目录与实现细节）；Spec OK with notes（P2：进度「正在提取术语…」判断与 `ensure_ledger` 内部门槛重复；邻块 context 按文本建索引，重复文本会复用首处邻居；鸭子类型假 LLM 引擎会静默丢掉 ledger/context）。均不阻塞合并，已留作后续清理。

## Comments

- Router 注：卡 04 已合入 integration branch，已包含 `facade.py`/`rpc.py` 的 `test_connection` 未保存 `base_url`/`model` 透传与对应测试；不要重写，先读现状、只补齐未完成的部分。
- 卡 02 已合入：`ensure_ledger(cache_root, paper_id, engine_id, target_language, blocks, engine, prompt_version=PROMPT_VERSION, transport=None)`；`llm.py` 已有 `base_url`/`model`/`key`/`transport` 只读属性、`llm_engine_id(model)`、`PROMPT_VERSION`。
