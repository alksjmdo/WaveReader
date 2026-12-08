mod export;
mod settings;
mod sidecar;

use base64::{engine::general_purpose::STANDARD, Engine as _};
use serde_json::Value;
use tauri::{Emitter, Manager, State};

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

fn translation_cache_dir(app: &tauri::AppHandle) -> Result<std::path::PathBuf, String> {
    let dir = app
        .path()
        .app_cache_dir()
        .map_err(|e| format!("无法定位缓存目录：{e}"))?;
    Ok(dir.join("translations"))
}

fn settings_view(current: &settings::Settings) -> SettingsView {
    SettingsView {
        engine: current.engine.clone(),
        target_language: current.target_language.clone(),
        sync_scroll: current.sync_scroll,
        has_deepl_key: settings::has_deepl_key(),
    }
}

#[tauri::command]
fn get_settings(app: tauri::AppHandle) -> Result<SettingsView, String> {
    let dir = config_dir(&app)?;
    let current = settings::load_settings(&dir);
    Ok(settings_view(&current))
}

#[tauri::command]
fn save_settings(app: tauri::AppHandle, input: SaveSettingsInput) -> Result<SettingsView, String> {
    let dir = config_dir(&app)?;
    let next = settings::Settings {
        engine: input.engine,
        target_language: input.target_language,
        sync_scroll: input.sync_scroll,
    };
    settings::save_settings(&dir, &next)?;
    if let Some(key) = input.deepl_key {
        if !key.trim().is_empty() {
            settings::set_deepl_key(key.trim())?;
        }
    }
    Ok(settings_view(&next))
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

#[tauri::command]
async fn generate_translation(
    app: tauri::AppHandle,
    state: State<'_, SidecarState>,
    path: String,
    source: Option<String>,
) -> Result<Value, String> {
    let current = settings::load_settings(&config_dir(&app)?);
    let key = if current.engine == "deepl" {
        settings::deepl_key()
            .filter(|value| !value.is_empty())
            .ok_or("请先在设置中填写 DeepL 密钥")?
    } else {
        String::new()
    };
    let cache_dir = translation_cache_dir(&app)?.to_string_lossy().to_string();
    let params = serde_json::json!({
        "path": path,
        "engine": current.engine,
        "target_language": current.target_language,
        "cache_dir": cache_dir,
        "key": key,
        "source_language": source,
    });
    let handle = state.handle();
    let emit_app = app.clone();
    tauri::async_runtime::spawn_blocking(move || {
        handle.call_streaming("generate_translation", params, |note| {
            if note.get("method").and_then(Value::as_str) == Some("progress") {
                if let Some(payload) = note.get("params") {
                    let _ = emit_app.emit("translation-progress", payload.clone());
                }
            }
        })
    })
    .await
    .map_err(|e| format!("sidecar 任务失败：{e}"))?
}

#[tauri::command]
async fn translated_cache_status(
    app: tauri::AppHandle,
    state: State<'_, SidecarState>,
    path: String,
) -> Result<Value, String> {
    let current = settings::load_settings(&config_dir(&app)?);
    let cache_dir = translation_cache_dir(&app)?.to_string_lossy().to_string();
    let handle = state.handle();
    tauri::async_runtime::spawn_blocking(move || {
        handle.call(
            "translation_status",
            serde_json::json!({
                "path": path,
                "engine": current.engine,
                "target_language": current.target_language,
                "cache_dir": cache_dir,
            }),
        )
    })
    .await
    .map_err(|e| format!("sidecar 任务失败：{e}"))?
}

#[tauri::command]
async fn export_translated_paper(
    app: tauri::AppHandle,
    state: State<'_, SidecarState>,
    path: String,
    translated_path: String,
) -> Result<Option<String>, String> {
    let current = settings::load_settings(&config_dir(&app)?);
    let cache_dir = translation_cache_dir(&app)?.to_string_lossy().to_string();
    let source = std::path::PathBuf::from(&path);
    let default_name = export::default_file_name(&source, &current.target_language);
    let mut dialog = rfd::FileDialog::new()
        .add_filter("PDF", &["pdf"])
        .set_file_name(default_name);
    if let Some(dir) = source.parent() {
        dialog = dialog.set_directory(dir);
    }
    let Some(chosen) = dialog.save_file() else {
        return Ok(None);
    };
    let destination = export::pdf_destination(chosen);
    let destination_string = destination.to_string_lossy().to_string();
    let params = serde_json::json!({
        "path": path,
        "destination": destination_string,
        "engine": current.engine,
        "target_language": current.target_language,
        "cache_dir": cache_dir,
        "translated_path": translated_path,
    });
    let handle = state.handle();
    tauri::async_runtime::spawn_blocking(move || handle.call("export_translation", params))
        .await
        .map_err(|e| format!("导出任务失败：{e}"))??;
    Ok(Some(destination_string))
}

fn packaged_sidecar(app: &tauri::App) -> Option<std::path::PathBuf> {
    let name = if cfg!(windows) {
        "wavreader-sidecar.exe"
    } else {
        "wavreader-sidecar"
    };
    let path = app
        .path()
        .resolve(
            format!("sidecar-dist/wavreader-sidecar/{name}"),
            tauri::path::BaseDirectory::Resource,
        )
        .ok()?;
    path.exists().then_some(path)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .setup(|app| {
            app.manage(SidecarState::new(packaged_sidecar(app)));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            pick_pdf,
            read_pdf,
            open_paper,
            get_settings,
            save_settings,
            clear_deepl_key,
            test_deepl_connection,
            generate_translation,
            translated_cache_status,
            export_translated_paper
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
