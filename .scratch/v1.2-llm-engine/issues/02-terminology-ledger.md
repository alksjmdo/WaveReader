# 02: Terminology Ledger extraction, cache, and injection

**What to build:** Per-Paper extraction of a fixed term → translation ledger before translation, cached on disk, injected into every LLM block request, never blocking generation on failure.

**Blocked by:** 01

**Status:** ready-for-agent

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

- [ ] A cached ledger file is reused without any network call.
- [ ] Fence-wrapped JSON parses; unparseable output yields an empty ledger, never an exception.
- [ ] Terms are capped at 40; fewer than 5 translatable blocks skips extraction entirely.
- [ ] Extraction failure retries once, then saves an empty ledger and lets generation continue.
- [ ] Hand-edited `terms` change the injected prompt on the next run.
