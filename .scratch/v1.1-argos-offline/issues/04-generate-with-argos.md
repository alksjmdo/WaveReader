# 04: Generate a Translated Paper with Argos (cache identity, guards, serial calls)

**What to build:** Generation honors the Argos engine end-to-end: prepare the offline model, translate serially, guard source language, and cache under a model-versioned identity.

**Blocked by:** 01, 02, 03

**Status:** ready-for-agent

## Context

- Cache directories are keyed by engine + target language today; Argos must use `argos-en-zh@1.9` so a model upgrade invalidates old translations without touching DeepL.
- `translation_status` (used on reopen) must resolve the same Argos cache identity, so it also needs the model directory/version.
- `argos.py` is not thread-safe; the generation pool must use concurrency 1 for Argos while DeepL keeps its current bounded concurrency.
- Source language comes from the Paper’s detected language; unknown may be treated as English; anything else fails clearly. No fallback to DeepL.

## Deliverable

- Sidecar generation path: when `engine == "argos"`, ensure the model is extracted, derive the cache engine id from model metadata, force serial translation, and report the model preparation through the existing progress channel.
- Rust commands `generate_translation` / `translated_cache_status` pass the Argos archive/model directory when the engine is Argos; DeepL paths unchanged.
- Frontend: nothing new beyond engine selection; errors surface in the existing banner.
- Tests: cache identity derivation, non-English guard, serial-call behavior (fake engine), and status lookup using the model-versioned id.
- Manual smoke on a fresh install with networking disabled: open a text paper, choose Argos, generate, compare, export, reopen (cache hit); confirm no console window and DeepL still works.

## Acceptance

- [ ] Argos generation completes on a fresh install with no network, after offline model preparation.
- [ ] Cache path uses `argos-en-zh@1.9`; reopening reuses it without retranslating; DeepL caches are untouched.
- [ ] Non-English Paper with Argos shows a clear error; nothing is sent anywhere.
- [ ] Argos engine calls are serialized; DeepL concurrency is unchanged.
- [ ] Progress shows model preparation and block count.
- [ ] Compare View and Export work with an Argos-generated Translated Paper.
