# Bundle the Argos offline engine via direct CTranslate2

We want a Translation Engine that works with no account, no network, and no first-use download, so v1.1 adds **Argos (offline)** alongside DeepL, English→简体中文 only, with the model shipped inside the installer. We do **not** ship the `argostranslate` runtime: every release depends on `stanza → torch` (~1.2 GB installed), which would make the installer ~1.5 GB and make PyInstaller packaging fragile. Instead the sidecar reads the same `.argosmodel` package (CTranslate2 model + `sentencepiece.model`) directly through `ctranslate2` and `sentencepiece`, keeping the extracted footprint near 205 MB. The `.argosmodel` (67.5 MB compressed) is a Tauri resource; on first Argos use it is extracted into app data and loaded from there.

## Considered Options

- **`argostranslate` library** (rejected): battle-tested and includes its own sentence handling, but the unconditional `stanza`/`torch` dependency pushes the installer to ~1.5 GB and is hard to freeze reliably.
- **Download the model on first use** (rejected): smaller installer, but violates the "works offline out of the box" requirement.
- **Direct `ctranslate2` + `sentencepiece`** (chosen): same model, ~205 MB extracted, translation output verified; we own sentence splitting and post-processing.
- **LLM engine** (deferred): better quality but needs a key/network, so it stays a separate future engine.

## Consequences

- Pin `ctranslate2==4.5.0`; 4.9.2 segfaults when loading this model. Runtime deps are ctranslate2, numpy, sentencepiece, pyyaml.
- Argos v1 supports only English originals and `zh-CN`. Selecting Argos restricts the Target Language to 简体中文; a non-English original shows a clear "Argos 仅支持英文原文" error rather than falling back.
- Sentence splitting inside a Text Block is our own light punctuation split, then re-joined; a small post-process removes spaces before Chinese punctuation. Argostranslate's bundled stanza tokenizer is unused.
- The model version (`1.9`) is part of the cache identity (`argos-en-zh@1.9`), so shipping a new model invalidates old Argos translations without touching DeepL caches.
- The CTranslate2 translator cache is not thread-safe: Argos generation must serialize engine calls (DeepL keeps bounded concurrency).
- The Argos model is CC-BY 4.0, so attribution appears in the README and in a settings "About / third-party licenses" section.
- Adding more languages later means shipping more `.argosmodel` packages and extending the model registry; the `TranslationEngine` contract does not change.
- No silent fallback to DeepL: missing/corrupt models surface a download/reinstall message in the existing error banner.
