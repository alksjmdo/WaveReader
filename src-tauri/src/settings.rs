use std::fs;
use std::path::Path;

use serde::{Deserialize, Serialize};

const KEYRING_SERVICE: &str = "WaveReader";
const KEYRING_USER: &str = "DeepL API key";

#[derive(Serialize, Deserialize, Clone)]
pub struct Settings {
    pub engine: String,
    pub target_language: String,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            engine: "deepl".into(),
            target_language: "zh-CN".into(),
        }
    }
}

#[derive(Serialize)]
pub struct SettingsView {
    pub engine: String,
    pub target_language: String,
    pub has_deepl_key: bool,
}

#[derive(Deserialize)]
pub struct SaveSettingsInput {
    pub engine: String,
    pub target_language: String,
    #[serde(default)]
    pub deepl_key: Option<String>,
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
