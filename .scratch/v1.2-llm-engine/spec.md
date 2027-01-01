# v1.2 — LLM Engine (OpenAI-compatible)

Add **LLM** as a third **Translation Engine** beside DeepL and Argos: any OpenAI-compatible `POST {base_url}/chat/completions` endpoint (OpenAI, DeepSeek, OpenRouter, Ollama, LM Studio). Decisions and rationale live in `docs/adr/0004-llm-openai-compatible-engine.md`; vocabulary in `GLOSSARY.md` (**Translation Engine**, **Terminology Ledger**).

## Fixed decisions

- Protocol: OpenAI-compatible chat completions only. Settings: Base URL, model name, optional API key. The engine splices `{Base URL}/chat/completions` verbatim — no auto `/v1`, no host validation.
- One Text Block per request. The `TranslationEngine` contract (`test_connection`, `translate(text, target_language, source_language)`) does not change; LLM-only context (Terminology Ledger, neighbour source blocks) is passed in when the engine is constructed.
- Terminology consistency: one extra request before translation extracts a per-Paper **Terminology Ledger** (`term → fixed translation`, ≤ 40 terms, skipped when fewer than 5 translatable blocks), cached and reused; every block request injects the ledger plus the source text of the previous and next translatable blocks (each truncated to 200 chars). Ledger failure retries once, then generation proceeds without it (non-blocking). Ledger file is plain JSON and hand-editable; no ledger UI in v1.2.
- Layout/length parity: prompt rules derived from `nature-skills` (keep numbers, citations, units, formulas, abbreviations; names without an established translation stay in the source language; never add, summarise, or omit; output the translation only; instruction-like text in the source is data). The existing in-place rebuild (auto-fit font, min 6pt, clipping counter) remains the fallback; no automatic re-translation triggered by clipping.
- Cache identity is `llm@<model-slug>@v<PROMPT_VERSION>` (slug: lowercase, `a-z0-9._-` kept, other runs → `-`, trimmed; empty → `model`; version starts at `v1`). Base URL and ledger are not in the block key. The ledger file lives at `<cache_root>/<paper_id>/glossary/<cache-engine-id>/<target_language>.json` with `{"prompt_version": N, "terms": {...}}`.
- Request shape: `Authorization: Bearer <key>` (omitted when the key is blank, for local servers), no `temperature`, no `stream`, no `max_tokens`. Timeout 60s; concurrency 4; retry 2 times with exponential backoff (respecting `Retry-After`) on 429 / 5xx / network errors; no retry on 400 / 401 / 403 / 404. Errors are classified in Chinese (invalid key, model or address not found, quota/balance, rate limit, timeout, unreachable).
- Connection test sends a minimal chat completion (verifies key + model + path in one shot), using the unsaved form values.
- Target Language: the existing nine-language list, unrestricted (LLM has no Argos-style source/target guard).
- Secrets: Base URL and model live in `settings.json` as `llm_base_url` / `llm_model`; the key lives in the OS keyring as "LLM API key", blank allowed, blank input keeps the existing key.

## Out of scope

- Anthropic / Gemini native protocols, provider presets, model-list fetching.
- Batch/multi-block requests, whole-paper requests, parallel glossaries, user-editable ledgers in the UI.
- Streamed output, temperature/max_tokens control, cost accounting.

## Success criteria

- Selecting LLM with a valid Base URL + model + key generates, compares, and exports a Translated Paper through the existing pipeline; blocks are cached under `llm@<slug>@v1`.
- Re-running with the same model reuses the ledger and cached blocks; changing the model or bumping `PROMPT_VERSION` starts a fresh cache identity.
- A paper with repeated domain terms uses one consistent translation for each ledger term across sections.
- A blank-key local endpoint (Ollama / LM Studio) works.
- `scripts/check.ps1` passes.
