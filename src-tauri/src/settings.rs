use std::fs;
use std::path::Path;

use serde::{Deserialize, Serialize};

pub const ARGOS_ENGINE: &str = "argos";

const KEYRING_SERVICE: &str = "WaveReader";
const KEYRING_USER: &str = "DeepL API key";

fn default_true() -> bool {
    true
}

#[derive(Serialize, Deserialize, Clone)]
pub struct Settings {
    pub engine: String,
    pub target_language: String,
    #[serde(default = "default_true")]
    pub sync_scroll: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            engine: "deepl".into(),
            target_language: "zh-CN".into(),
            sync_scroll: true,
        }
    }
}

#[derive(Serialize)]
pub struct SettingsView {
    pub engine: String,
    pub target_language: String,
    pub sync_scroll: bool,
    pub has_deepl_key: bool,
}

#[derive(Deserialize)]
pub struct SaveSettingsInput {
    pub engine: String,
    pub target_language: String,
    #[serde(default = "default_true")]
    pub sync_scroll: bool,
    #[serde(default)]
    pub deepl_key: Option<String>,
}

pub fn normalize_target_language(engine: &str, target_language: &str) -> String {
    if engine == ARGOS_ENGINE {
        "zh-CN".to_string()
    } else {
        target_language.to_string()
    }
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

fn credential_entry() -> Result<keyring::Entry, String> {
    keyring::Entry::new(KEYRING_SERVICE, KEYRING_USER)
        .map_err(|e| format!("无法访问系统凭据库：{e}"))
}

pub fn deepl_key() -> Option<String> {
    credential_entry().ok()?.get_password().ok()
}

pub fn has_deepl_key() -> bool {
    deepl_key().map(|key| !key.is_empty()).unwrap_or(false)
}

pub fn set_deepl_key(key: &str) -> Result<(), String> {
    let entry = credential_entry()?;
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_enables_sync_scroll() {
        assert!(Settings::default().sync_scroll);
    }

    #[test]
    fn missing_field_defaults_to_sync_on() {
        let parsed: Settings =
            serde_json::from_str(r#"{"engine":"deepl","target_language":"zh-CN"}"#).unwrap();
        assert!(parsed.sync_scroll);
    }

    #[test]
    fn explicit_false_survives_round_trip() {
        let settings = Settings {
            engine: "deepl".into(),
            target_language: "zh-CN".into(),
            sync_scroll: false,
        };
        let raw = serde_json::to_string(&settings).unwrap();
        let back: Settings = serde_json::from_str(&raw).unwrap();
        assert!(!back.sync_scroll);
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
}
