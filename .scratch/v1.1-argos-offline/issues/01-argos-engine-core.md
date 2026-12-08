# 01: Argos offline engine core (direct CTranslate2)

**What to build:** A Python sidecar Translation Engine that loads the bundled Argos en→zh model directly through CTranslate2 + sentencepiece and translates text with no network. No `argostranslate` runtime.

**Blocked by:** None

**Status:** ready-for-agent

## Context

- Model package layout (zip): `translate-en_zh-1_9/{README.md, metadata.json, model/{config.json,model.bin,shared_vocabulary.json}, sentencepiece.model, stanza/...}`.
- `metadata.json` carries `package_version: "1.9"`, `from_code: "en"`, `to_code: "zh"`.
- Pin `ctranslate2==4.5.0`; 4.9.2 segfaults loading this model. Runtime deps: numpy, sentencepiece, pyyaml.
- The model's `config.json` applies BOS/EOS; verified: `sp.encode → translator.translate_batch → sp.decode` returns correct Chinese with no manual special tokens.
- The cached CTranslate2 translator is not thread-safe; the engine itself must not be called concurrently.

## Deliverable

- `sidecar/wavreader_sidecar/argos.py`:
  - load a model directory (containing `model/`, `sentencepiece.model`, `metadata.json`), expose model version/status, and fail with a clear Chinese message when missing/corrupt;
  - `translate(text, target_language, source_language)`:
    - only `en → zh-CN`; anything else raises a clear error;
    - split the Text Block into sentences on `.?!;` with light abbreviation guards, translate each, re-join;
    - post-process: remove spaces before `，。！？；：、”）》` and collapse duplicates.
  - implement `TranslationEngine` (`test_connection()` reports model readiness/version locally, never network).
- Engine factory accepts `"argos"` (keep DeepL unchanged).
- Unit tests with a fake translator for splitting/joining/post-processing, metadata parsing, and model-status errors; a real-model test runs only when `WAVREADER_ARGOS_MODEL_DIR` is set (manual/dev), otherwise skipped.

## Acceptance

- [ ] `ctranslate2==4.5.0` + numpy/sentencepiece/pyyaml are declared in the sidecar requirements and install on Python 3.9 / Windows.
- [ ] A model directory can be loaded and reports version `1.9` / ready.
- [ ] `en → zh-CN` translation of a punctuation-rich paragraph works and Chinese punctuation has no stray leading spaces.
- [ ] Non-English source or unsupported target raises a clear error (no network, no fallback).
- [ ] Missing/corrupt model produces a clear error.
- [ ] Fake-backed tests cover split/join/post-process; real-model test is opt-in via env var.
