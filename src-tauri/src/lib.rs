mod settings;
mod sidecar;

use base64::{engine::general_purpose::STANDARD, Engine as _};
use serde_json::Value;
use tauri::{Manager, State};

use settings::{SaveSettingsInput, SettingsView};
use sidecar::SidecarState;

#[tauri::command]
fn pick_pdf() -> Result<Option<String>, String> {
    let file = rfd::FileDialog::new()
        .add_filter("PDF", &["pdf"])
        .pick_file();
    Ok(file.map(|p| p.to_string_lossy().to_string()))
}

#[tauri::command]
async fn read_pdf(path: String) -> Result<String, String> {
    let bytes = std::fs::read(&path).map_err(|e| format!("无法读取文件：{e}"))?;
    let is_pdf = bytes
        .windows(4)
        .take(1024)
        .any(|window| window == b"%PDF");
    if !is_pdf {
        return Err("该文件不是有效的 PDF".into());
    }
    Ok(STANDARD.encode(bytes))
}

#[tauri::command]
async fn open_paper(state: State<'_, SidecarState>, path: String) -> Result<Value, String> {
    let handle = state.handle();
    tauri::async_runtime::spawn_blocking(move || {
        handle.call("open_paper", serde_json::json!({ "path": path }))
    })
    .await
    .map_err(|e| format!("sidecar 任务失败：{e}"))?
}

fn config_dir(app: &tauri::AppHandle) -> Result<std::path::PathBuf, String> {
    app.path()
        .app_config_dir()
        .map_err(|e| format!("无法定位配置目录：{e}"))
}

#[tauri::command]
fn get_settings(app: tauri::AppHandle) -> Result<SettingsView, String> {
    let dir = config_dir(&app)?;
    let current = settings::load_settings(&dir);
    Ok(SettingsView {
        engine: current.engine,
        target_language: current.target_language,
        has_deepl_key: settings::has_deepl_key(),
    })
}

#[tauri::command]
fn save_settings(app: tauri::AppHandle, input: SaveSettingsInput) -> Result<SettingsView, String> {
    let dir = config_dir(&app)?;
    let current = settings::Settings {
        engine: input.engine,
        target_language: input.target_language,
    };
    settings::save_settings(&dir, &current)?;
    if let Some(key) = input.deepl_key {
        if !key.trim().is_empty() {
            settings::set_deepl_key(key.trim())?;
        }
    }
    Ok(SettingsView {
        engine: current.engine,
        target_language: current.target_language,
        has_deepl_key: settings::has_deepl_key(),
    })
}

#[tauri::command]
fn clear_deepl_key() -> Result<(), String> {
    settings::set_deepl_key("")
}

#[tauri::command]
async fn test_deepl_connection(
    state: State<'_, SidecarState>,
    key: Option<String>,
) -> Result<Value, String> {
    let resolved = match key {
        Some(value) if !value.trim().is_empty() => value.trim().to_string(),
        _ => settings::deepl_key()
            .filter(|value| !value.is_empty())
            .ok_or("请先在设置中填写 DeepL 密钥")?,
    };
    let handle = state.handle();
    tauri::async_runtime::spawn_blocking(move || {
        handle.call(
            "test_connection",
            serde_json::json!({ "engine": "deepl", "key": resolved }),
        )
    })
    .await
    .map_err(|e| format!("sidecar 任务失败：{e}"))?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .manage(SidecarState::new())
        .invoke_handler(tauri::generate_handler![
            pick_pdf,
            read_pdf,
            open_paper,
            get_settings,
            save_settings,
            clear_deepl_key,
            test_deepl_connection
        ])
        .build(tauri::generate_context!())
        .expect("error while building tauri application");
    app.run(|app_handle, event| {
        if let tauri::RunEvent::Exit = event {
            if let Some(state) = app_handle.try_state::<SidecarState>() {
                state.shutdown();
            }
        }
    });
}
