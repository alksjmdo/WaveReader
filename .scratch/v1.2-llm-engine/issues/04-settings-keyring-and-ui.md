# 04: LLM settings, keyring entry, and settings UI

**What to build:** Settings for the LLM engine — Base URL, model name, optional API key, a connection test using unsaved values — replacing the disabled “LLM（即将支持）” placeholder in the UI.

**Blocked by:** 01

**Status:** ready-for-agent

## Context

- Settings are flat in `src-tauri/src/settings.rs` (`engine`, `target_language`, `sync_scroll`) and surfaced through `SettingsView`; DeepL's key lives in the OS keyring under service "WaveReader", user "DeepL API key".
- LLM key: same keyring pattern, user "LLM API key"; blank key allowed (local servers); a blank form input keeps the saved key; a separate `clear_llm_key` command removes it.
- LLM Base URL and model live in `settings.json` as `llm_base_url` and `llm_model` with `#[serde(default)]` empty-string defaults so existing `settings.json` files load unchanged.
- `normalize_target_language` must leave LLM's requested Target Language untouched (only Argos forces `zh-CN`).
- Connection test: `test_engine_connection` gains optional `base_url` and `model` inputs so the form can test before saving; for `llm` it uses the form values when present, else saved settings, and the form key when present, else the keyring.
- The settings panel keeps the engine dropdown; `LLM` becomes selectable; Base URL and model are required text inputs with placeholders (`https://api.openai.com/v1`, `gpt-4o-mini`); the key field is a password input with “已保存（留空则保持不变）” semantics and a clear button; no provider presets or model list.

## Deliverable

- `settings.rs`: fields, defaults, keyring helpers (`llm_key`, `has_llm_key`, `set_llm_key`), serde tests.
- `lib.rs`: `SettingsView` (`llm_base_url`, `llm_model`, `has_llm_key`), `SaveSettingsInput` (`llm_base_url?`, `llm_model?`, `llm_key?`), `clear_llm_key`, extended `test_engine_connection`.
- `src/lib/settings.ts` + `src/components/SettingsPanel.tsx`: types, fields, enable the LLM option, test connection, clear key.
- `src/lib/engines.test.ts`: LLM keeps the full Target Language list.
- Missing Base URL / model surfaces a clear Chinese error before any request.

## Acceptance

- [ ] Selecting LLM persists `engine: "llm"` with its Base URL and model; reload restores them.
- [ ] Saving a blank key keeps the stored key; clearing removes it; a blank key can still run a local endpoint.
- [ ] Connection test works with unsaved Base URL / model / key values and reports success or a classified Chinese error.
- [ ] With LLM selected, all nine Target Languages remain selectable.
- [ ] Old `settings.json` files without the new fields load with empty defaults.
