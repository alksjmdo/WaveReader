use std::fs;
use std::path::Path;

use serde::{Deserialize, Serialize};

pub const ARGOS_ENGINE: &str = "argos";

const KEYRING_SERVICE: &str = "WaveReader";
const DEEPL_KEYRING_USER: &str = "DeepL API key";
const LLM_KEYRING_USER: &str = "LLM API key";

fn default_true() -> bool {
    true
}

#[derive(Serialize, Deserialize, Clone)]
pub struct Settings {
    pub engine: String,
    pub target_language: String,
    #[serde(default = "default_true")]
    pub sync_scroll: bool,
    #[serde(default)]
    pub llm_base_url: String,
    #[serde(default)]
    pub llm_model: String,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            engine: "deepl".into(),
            target_language: "zh-CN".into(),
            sync_scroll: true,
            llm_base_url: String::new(),
            llm_model: String::new(),
        }
    }
}

#[derive(Serialize)]
pub struct SettingsView {
    pub engine: String,
    pub target_language: String,
    pub sync_scroll: bool,
    pub has_deepl_key: bool,
    pub llm_base_url: String,
    pub llm_model: String,
    pub has_llm_key: bool,
}

#[derive(Deserialize)]
pub struct SaveSettingsInput {
    pub engine: String,
    pub target_language: String,
    #[serde(default = "default_true")]
    pub sync_scroll: bool,
    #[serde(default)]
    pub deepl_key: Option<String>,
    #[serde(default)]
    pub llm_base_url: Option<String>,
    #[serde(default)]
    pub llm_model: Option<String>,
    #[serde(default)]
    pub llm_key: Option<String>,
}

pub struct LlmConnectionInput {
    pub base_url: String,
    pub model: String,
    pub key: String,
}

pub fn normalize_target_language(engine: &str, target_language: &str) -> String {
    if engine == ARGOS_ENGINE {
        "zh-CN".to_string()
    } else {
        target_language.to_string()
    }
}

pub fn apply_save(current: &Settings, input: &SaveSettingsInput) -> Settings {
    Settings {
        engine: input.engine.clone(),
        target_language: normalize_target_language(&input.engine, &input.target_language),
        sync_scroll: input.sync_scroll,
        llm_base_url: form_or_saved(input.llm_base_url.as_deref(), &current.llm_base_url),
        llm_model: form_or_saved(input.llm_model.as_deref(), &current.llm_model),
    }
}

fn form_or_saved(form: Option<&str>, saved: &str) -> String {
    match form {
        Some(value) => value.trim().to_string(),
        None => saved.trim().to_string(),
    }
}

pub fn changed_key(input: Option<&str>) -> Option<&str> {
    input.map(str::trim).filter(|key| !key.is_empty())
}

fn present_or_saved(form: Option<&str>, saved: &str) -> String {
    match form.map(str::trim).filter(|value| !value.is_empty()) {
        Some(value) => value.to_string(),
        None => saved.trim().to_string(),
    }
}

pub fn resolve_llm_connection_inputs(
    saved: &Settings,
    form_base_url: Option<&str>,
    form_model: Option<&str>,
    form_key: Option<&str>,
    stored_key: Option<String>,
) -> Result<LlmConnectionInput, String> {
    let base_url = present_or_saved(form_base_url, &saved.llm_base_url);
    if base_url.is_empty() {
        return Err("请先填写 LLM Base URL".into());
    }
    let model = present_or_saved(form_model, &saved.llm_model);
    if model.is_empty() {
        return Err("请先填写 LLM 模型名称".into());
    }
    let key = changed_key(form_key)
        .map(str::to_string)
        .or_else(|| {
            stored_key
                .map(|value| value.trim().to_string())
                .filter(|value| !value.is_empty())
        })
        .unwrap_or_default();
    Ok(LlmConnectionInput {
        base_url,
        model,
        key,
    })
}

pub fn load_settings(dir: &Path) -> Settings {
    let raw = match fs::read_to_string(dir.join("settings.json")) {
        Ok(raw) => raw,
        Err(_) => return Settings::default(),
    };
    serde_json::from_str(&raw).unwrap_or_default()
}

pub fn save_settings(dir: &Path, settings: &Settings) -> Result<(), String> {
    fs::create_dir_all(dir).map_err(|e| format!("无法创建配置目录：{e}"))?;
    let raw = serde_json::to_string_pretty(settings).map_err(|e| format!("无法序列化设置：{e}"))?;
    fs::write(dir.join("settings.json"), raw).map_err(|e| format!("无法保存设置：{e}"))
}

fn credential_entry(user: &str) -> Result<keyring::Entry, String> {
    keyring::Entry::new(KEYRING_SERVICE, user).map_err(|e| format!("无法访问系统凭据库：{e}"))
}

fn read_key(user: &str) -> Option<String> {
    credential_entry(user).ok()?.get_password().ok()
}

fn write_key(user: &str, key: &str) -> Result<(), String> {
    let entry = credential_entry(user)?;
    if key.is_empty() {
        entry
            .delete_credential()
            .map_err(|e| format!("无法清除密钥：{e}"))
    } else {
        entry
            .set_password(key)
            .map_err(|e| format!("无法保存密钥：{e}"))
    }
}

pub fn deepl_key() -> Option<String> {
    read_key(DEEPL_KEYRING_USER)
}

pub fn has_deepl_key() -> bool {
    deepl_key().map(|key| !key.is_empty()).unwrap_or(false)
}

pub fn set_deepl_key(key: &str) -> Result<(), String> {
    write_key(DEEPL_KEYRING_USER, key)
}

pub fn llm_key() -> Option<String> {
    read_key(LLM_KEYRING_USER)
}

pub fn has_llm_key() -> bool {
    llm_key().map(|key| !key.is_empty()).unwrap_or(false)
}

pub fn set_llm_key(key: &str) -> Result<(), String> {
    write_key(LLM_KEYRING_USER, key)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn save_input(engine: &str, target_language: &str) -> SaveSettingsInput {
        SaveSettingsInput {
            engine: engine.into(),
            target_language: target_language.into(),
            sync_scroll: true,
            deepl_key: None,
            llm_base_url: None,
            llm_model: None,
            llm_key: None,
        }
    }

    #[test]
    fn default_enables_sync_scroll() {
        assert!(Settings::default().sync_scroll);
    }

    #[test]
    fn default_llm_fields_are_empty() {
        let settings = Settings::default();
        assert_eq!(settings.llm_base_url, "");
        assert_eq!(settings.llm_model, "");
    }

    #[test]
    fn missing_field_defaults_to_sync_on() {
        let parsed: Settings =
            serde_json::from_str(r#"{"engine":"deepl","target_language":"zh-CN"}"#).unwrap();
        assert!(parsed.sync_scroll);
    }

    #[test]
    fn old_settings_without_llm_fields_load_empty_defaults() {
        let parsed: Settings =
            serde_json::from_str(r#"{"engine":"deepl","target_language":"zh-CN"}"#).unwrap();
        assert_eq!(parsed.llm_base_url, "");
        assert_eq!(parsed.llm_model, "");
    }

    #[test]
    fn explicit_false_survives_round_trip() {
        let settings = Settings {
            engine: "deepl".into(),
            target_language: "zh-CN".into(),
            sync_scroll: false,
            llm_base_url: String::new(),
            llm_model: String::new(),
        };
        let raw = serde_json::to_string(&settings).unwrap();
        let back: Settings = serde_json::from_str(&raw).unwrap();
        assert!(!back.sync_scroll);
    }

    #[test]
    fn llm_settings_round_trip() {
        let settings = Settings {
            engine: "llm".into(),
            target_language: "ja".into(),
            sync_scroll: false,
            llm_base_url: "https://api.openai.com/v1".into(),
            llm_model: "gpt-4o-mini".into(),
        };
        let raw = serde_json::to_string(&settings).unwrap();
        let back: Settings = serde_json::from_str(&raw).unwrap();
        assert_eq!(back.engine, "llm");
        assert_eq!(back.target_language, "ja");
        assert_eq!(back.llm_base_url, "https://api.openai.com/v1");
        assert_eq!(back.llm_model, "gpt-4o-mini");
    }

    #[test]
    fn save_and_load_restores_llm_settings() {
        let dir = std::env::temp_dir().join(format!(
            "wavreader-settings-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let settings = Settings {
            engine: "llm".into(),
            target_language: "ja".into(),
            sync_scroll: false,
            llm_base_url: "https://api.openai.com/v1".into(),
            llm_model: "gpt-4o-mini".into(),
        };
        save_settings(&dir, &settings).unwrap();
        let loaded = load_settings(&dir);
        assert_eq!(loaded.engine, "llm");
        assert_eq!(loaded.target_language, "ja");
        assert!(!loaded.sync_scroll);
        assert_eq!(loaded.llm_base_url, "https://api.openai.com/v1");
        assert_eq!(loaded.llm_model, "gpt-4o-mini");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn argos_forces_simplified_chinese_target() {
        assert_eq!(normalize_target_language("argos", "ja"), "zh-CN");
        assert_eq!(normalize_target_language("argos", "zh-CN"), "zh-CN");
    }

    #[test]
    fn deepl_keeps_requested_target() {
        assert_eq!(normalize_target_language("deepl", "ja"), "ja");
    }

    #[test]
    fn llm_keeps_requested_target() {
        assert_eq!(normalize_target_language("llm", "ja"), "ja");
        assert_eq!(normalize_target_language("llm", "ru"), "ru");
    }

    #[test]
    fn apply_save_persists_llm_fields() {
        let current = Settings::default();
        let mut input = save_input("llm", "ja");
        input.llm_base_url = Some(" https://api.openai.com/v1 ".into());
        input.llm_model = Some(" gpt-4o-mini ".into());

        let next = apply_save(&current, &input);

        assert_eq!(next.engine, "llm");
        assert_eq!(next.target_language, "ja");
        assert_eq!(next.llm_base_url, "https://api.openai.com/v1");
        assert_eq!(next.llm_model, "gpt-4o-mini");
    }

    #[test]
    fn apply_save_keeps_saved_llm_fields_when_omitted() {
        let current = Settings {
            engine: "llm".into(),
            target_language: "ja".into(),
            sync_scroll: true,
            llm_base_url: "https://saved.example/v1".into(),
            llm_model: "saved-model".into(),
        };

        let next = apply_save(&current, &save_input("deepl", "zh-CN"));

        assert_eq!(next.engine, "deepl");
        assert_eq!(next.llm_base_url, "https://saved.example/v1");
        assert_eq!(next.llm_model, "saved-model");
    }

    #[test]
    fn changed_key_ignores_blank_input_and_trims() {
        assert_eq!(changed_key(None), None);
        assert_eq!(changed_key(Some("")), None);
        assert_eq!(changed_key(Some("   ")), None);
        assert_eq!(changed_key(Some("  secret  ")), Some("secret"));
    }

    #[test]
    fn resolve_llm_connection_prefers_form_values_and_form_key() {
        let saved = Settings {
            engine: "llm".into(),
            target_language: "zh-CN".into(),
            sync_scroll: true,
            llm_base_url: "https://saved.example/v1".into(),
            llm_model: "saved-model".into(),
        };

        let resolved = resolve_llm_connection_inputs(
            &saved,
            Some(" https://form.example/v1 "),
            Some(" form-model "),
            Some(" form-key "),
            Some("stored-key".into()),
        )
        .unwrap();

        assert_eq!(resolved.base_url, "https://form.example/v1");
        assert_eq!(resolved.model, "form-model");
        assert_eq!(resolved.key, "form-key");
    }

    #[test]
    fn resolve_llm_connection_falls_back_to_saved_settings_and_keyring() {
        let saved = Settings {
            engine: "llm".into(),
            target_language: "zh-CN".into(),
            sync_scroll: true,
            llm_base_url: "https://saved.example/v1".into(),
            llm_model: "saved-model".into(),
        };

        let resolved = resolve_llm_connection_inputs(
            &saved,
            Some("  "),
            None,
            Some(""),
            Some(" stored-key ".into()),
        )
        .unwrap();

        assert_eq!(resolved.base_url, "https://saved.example/v1");
        assert_eq!(resolved.model, "saved-model");
        assert_eq!(resolved.key, "stored-key");
    }

    #[test]
    fn resolve_llm_connection_allows_blank_key_for_local_servers() {
        let saved = Settings {
            engine: "llm".into(),
            target_language: "zh-CN".into(),
            sync_scroll: true,
            llm_base_url: "http://localhost:11434/v1".into(),
            llm_model: "llama3".into(),
        };

        let resolved = resolve_llm_connection_inputs(&saved, None, None, None, None).unwrap();

        assert_eq!(resolved.base_url, "http://localhost:11434/v1");
        assert_eq!(resolved.model, "llama3");
        assert_eq!(resolved.key, "");
    }

    #[test]
    fn resolve_llm_connection_reports_missing_base_url() {
        let saved = Settings::default();

        let error = resolve_llm_connection_inputs(&saved, None, Some("gpt-4o-mini"), None, None)
            .err()
            .unwrap();

        assert!(error.contains("Base URL"));
    }

    #[test]
    fn resolve_llm_connection_reports_missing_model() {
        let saved = Settings::default();

        let error = resolve_llm_connection_inputs(
            &saved,
            Some("https://api.example.com/v1"),
            None,
            None,
            None,
        )
        .err()
        .unwrap();

        assert!(error.contains("模型"));
    }
}
