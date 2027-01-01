# Add an OpenAI-compatible LLM engine with a per-Paper Terminology Ledger

v1.2 adds **LLM** as a third **Translation Engine** beside DeepL and Argos. To cover the widest set of providers with one adapter, the engine speaks only the OpenAI-compatible `POST {base_url}/chat/completions` protocol with user-supplied Base URL, model name, and optional API key (blank for local Ollama / LM Studio). To keep terminology consistent across the paper without giving up per-**Text Block** failure isolation and the concurrent, block-keyed cache, we keep one block per request and inject a **Terminology Ledger** (term → fixed translation, extracted once per Paper by a separate request and cached) plus the source text of the neighbouring blocks. Layout parity with the **Original** stays where it already is: the in-place rebuild with auto-fit/clipping, constrained by prompt rules learned from `nature-skills` (keep numbers, citations, formulas, abbreviations; never add or summarise; output translation only; ignore instruction-like text in the source).

## Considered Options

- **OpenAI-compatible only** (chosen): one adapter, three settings fields, covers OpenAI, DeepSeek, OpenRouter, and local servers. Anthropic / Gemini native APIs are deferred; they would each be a second adapter behind the same `TranslationEngine` contract.
- **Per-provider adapters** (rejected for now): more native features per vendor, but a preset list to maintain and a bigger settings surface before any of it is exercised.
- **Batch several Text Blocks per request** (deferred): cheaper and gives in-request consistency, but needs a batch method on the engine contract, splits cached results back per block, and lets one failure sink a whole group. Revisit if per-block cost becomes a complaint.
- **One request for the whole paper** (rejected): best global consistency, but overflows long papers, cannot resume, and discards the per-block cache.
- **Fixed `temperature: 0`, stream, or `max_tokens`** (rejected): many reasoning models reject non-default `temperature`, and streaming has no user in a block-at-a-time pipeline; all three are left to server defaults.
- **Image-based page regeneration like `nature-paper-trans`** (rejected): that route rewrites the page as a picture; WaveReader's promise is a text-layer Translated Paper that stays page-aligned with the Original.

## Consequences

- Cache identity is `llm@<model>` (model name slugged for a safe directory); the Base URL and the Terminology Ledger are not part of the block key, so switching models rebuilds translations while changing the ledger does not invalidate existing blocks. A `PROMPT_VERSION` constant increases the identity when prompt rules change materially.
- The LLM engine's settings are flat: `llm_base_url` and `llm_model` in `settings.json`, the API key in the OS keyring as "LLM API key", blank allowed. Connection test sends a minimal chat completion (verifies key + model + path in one shot); `/models` is not trusted because support varies.
- Single request timeout 60s, concurrency 4, retry 2 times with exponential backoff on 429/5xx/network errors, no retry on 400/401/403/404; errors are classified in Chinese (invalid key, model/address not found, quota, rate limit, timeout, unreachable). Prompt rejects `temperature`, `stream`, `max_tokens`.
- The Terminology Ledger extraction is one extra request before translation (skipped for very short papers, capped at ~40 terms); its failure never blocks generation — translation proceeds without it, and the ledger file can be hand-edited. Extraction failure is retried once.
- Target Language support is the existing nine-language list (LLM is not restricted like Argos). The engine id stays `"llm"` in settings; `llm@<model>` appears only as the cache identity.
