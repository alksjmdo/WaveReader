# 02: Terminology Ledger extraction, cache, and injection

**What to build:** Per-Paper extraction of a fixed term → translation ledger before translation, cached on disk, injected into every LLM block request, never blocking generation on failure.

**Blocked by:** 01

**Status:** resolved

## Context

- Resume the vocabulary from `nature-shared/core/terminology-ledger.md`: one canonical translation per recurring domain term; do not coin terms; record the source form and its fixed translation.
- Input for extraction: the concatenated text of translatable Text Blocks (capped around 8k chars, preferring earlier occurrences so the abstract/intro definitions are covered).
- Skip extraction when there are fewer than 5 translatable blocks.
- Storage: `<cache_root>/<paper_id>/glossary/<llm@slug@vN>/<target_language>.json` with `{"prompt_version": N, "terms": {"source term": "译法"}}`. Read: ignore unknown fields; reuse when the file exists (even if `terms` is empty); write `terms: {}` after a failed or empty extraction so it is not retried on every generate.
- A model may wrap JSON in ```json fences or add prose; strip fences and take the first parseable object. Cap at 40 terms (keep first 40 in model order).
- Hand-editing the file is supported: it is read as-is on the next generation.

## Deliverable

- `sidecar/wavreader_sidecar/terminology.py`:
  - `ledger_path(cache_root, paper_id, engine_id, target_language)`;
  - `load_ledger(path)` / `save_ledger(path, prompt_version, terms)`;
  - `extract_ledger(text, engine, target_language, transport=None)` — one chat request asking for a JSON object of recurring terms → fixed translations; retries once on network/HTTP failure; returns `dict[str, str]` or `None`;
  - `ensure_ledger(...)` — skip (<5 blocks), reuse cached file, else extract, cap 40, save, and return terms (empty dict on failure; never raises to the caller);
  - prompt builder for extraction (English system prompt, JSON-only output).
- `tests/test_terminology.py`: parse with/without fences, 40-term truncation, `<5` blocks skip, retry-once-then-empty, cached file reuse, hand-edited file honoured, unknown fields ignored, empty file written.

## Acceptance

- [x] A cached ledger file is reused without any network call.
- [x] Fence-wrapped JSON parses; unparseable output yields an empty ledger, never an exception.
- [x] Terms are capped at 40; fewer than 5 translatable blocks skips extraction entirely.
- [x] Extraction failure retries once, then saves an empty ledger and lets generation continue.
- [x] Hand-edited `terms` change the injected prompt on the next run.

## Comments

- Worker 完成（commit `84389a9`），`scripts/check.ps1` 全通过（pytest 182 passed, 1 skipped）。
- 两轴 review：Standards OK with notes（P2：重试/请求逻辑与 llm.py 重复且有语义分叉；`HttpTransport` 重定义；测试名用 glossary 而 GLOSSARY 说 Terminology Ledger）；Spec OK with notes（P2：缓存存在且块数 <5 的判定顺序、块数未过滤空白块、提取对任意 4xx 也重试了一次与 spec「no retry on 4xx」不符）。均不阻塞合并，已留作后续清理。
- 交接：`ensure_ledger(cache_root, paper_id, engine_id, target_language, blocks, engine, prompt_version=PROMPT_VERSION, transport=None)`；卡 03 接线时按此调用。
