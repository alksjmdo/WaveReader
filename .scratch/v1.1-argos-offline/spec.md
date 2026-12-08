# v1.1 — Argos Offline Engine

Add a free, fully offline **Translation Engine** option (Argos, English→简体中文) alongside DeepL, with the model bundled in the installer. Decisions and rationale live in `docs/adr/0003-bundled-argos-offline-engine.md`; vocabulary in `GLOSSARY.md` (**Translation Engine**, **Offline Model**).

## Fixed decisions

- Runtime is **direct CTranslate2 4.5.0 + sentencepiece** against the Argos `.argosmodel`. Do not ship `argostranslate` (it pulls `stanza`/`torch`, ~1.5 GB).
- Model `translate-en_zh-1_9.argosmodel` (67.5 MB, SHA-256 `433E7C4F034D87FBE2353161E05F18646D7999452F801A4E1F0378522B9850AB`) ships as a Tauri resource and is extracted to app data on first Argos use. No first-use network.
- Scope: English originals → 简体中文 only. DeepL remains the default engine.
- No silent fallback to DeepL. Missing/corrupt model shows a clear error.
- Cache identity includes the model version: `argos-en-zh@1.9`.
- Argos generation serializes engine calls (CTranslate2 cached translator is not thread-safe); DeepL keeps bounded concurrency.
- Attribution: README + settings “About / third-party licenses” (model is CC-BY 4.0).

## Out of scope

- Other target languages / other Argos models (future).
- An LLM engine.
- Downloading models, telemetry, or any network use by Argos.

## Success criteria

- A fresh install works with the network disabled: select Argos, generate, compare, export.
- DeepL behavior and caches are unchanged.
- Installer growth is roughly one compressed model plus a small runtime.
