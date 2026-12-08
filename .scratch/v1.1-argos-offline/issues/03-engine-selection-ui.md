# 03: Engine selection UI, model check, target restriction, attribution

**What to build:** Let the user choose “DeepL” or “Argos（离线）” in settings; show whether the offline model is ready; restrict Argos to English→简体中文.

**Blocked by:** 01, 02

**Status:** ready-for-agent

## Context

- Settings already persist `engine`; generation already tolerates a non-`deepl` engine without a key (`lib.rs` only requires a DeepL key when `engine == "deepl"`).
- `test_deepl_connection` is DeepL-specific; Argos needs a local model check via the sidecar (no network).
- The Argos model is CC-BY 4.0 and must be attributed in the README and in a settings “About / third-party licenses” section.

## Deliverable

- Settings panel:
  - engine dropdown: DeepL, Argos（离线）; keep LLM disabled;
  - selecting Argos sets/restricts the Target Language to 简体中文 (and the select shows only that option while Argos is active);
  - DeepL key/test controls show only for DeepL; for Argos show “检查模型”, reporting “模型已就绪（en→zh 1.9）” or a clear missing/extract error;
  - “About / third-party licenses” text: Argos/OPUS model, CC-BY 4.0, link.
- Rust: a generic engine-check command (or branch inside the existing one) that for Argos calls the sidecar model status/extraction with the resolved archive + app-data model dir, and for DeepL keeps current behavior.
- Frontend tests/typecheck: settings view shape includes the engine; `pnpm build` passes.
- README attribution added.

## Acceptance

- [ ] Engine dropdown persists `argos` and reloads it.
- [ ] With Argos selected, Target Language is forced to zh-CN and other languages cannot be chosen.
- [ ] “检查模型” succeeds offline when the bundled archive is extractable, and shows the model version; failure is a clear Chinese error.
- [ ] DeepL key controls are hidden/irrelevant for Argos; switching back restores them unchanged.
- [ ] README and settings show the CC-BY 4.0 attribution.
