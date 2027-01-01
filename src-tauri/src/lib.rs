mod export;
mod settings;
mod sidecar;

use std::path::PathBuf;

use base64::{Engine as _, engine::general_purpose::STANDARD};
use serde_json::Value;
use tauri::{Emitter, Manager, State};

use settings::{ARGOS_ENGINE, SaveSettingsInput, SettingsView};
use sidecar::SidecarState;

#[tauri::command]
fn pick_pdf() -> Result<Option<String>, String> {
    let file = rfd::FileDialog::new()
        .add_filter("PDF", &["pdf"])
        .pick_file();
    Ok(file.map(|p| p.to_string_lossy().to_string()))
}

fn pdf_paths(paths: Option<Vec<PathBuf>>) -> Vec<String> {
    paths
        .unwrap_or_default()
        .into_iter()
        .map(|path| path.to_string_lossy().to_string())
        .collect()
}

#[tauri::command]
fn pick_pdfs() -> Result<Vec<String>, String> {
    let files = rfd::FileDialog::new()
        .add_filter("PDF", &["pdf"])
        .pick_files();
    Ok(pdf_paths(files))
}

#[tauri::command]
async fn read_pdf(path: String) -> Result<String, String> {
    let bytes = std::fs::read(&path).map_err(|e| format!("无法读取文件：{e}"))?;
    let is_pdf = bytes.windows(4).take(1024).any(|window| window == b"%PDF");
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

const ARGOS_MODEL_VERSION: &str = "1.9";
const ARGOS_ARCHIVE: &str = "argos-models/translate-en_zh-1_9.argosmodel";

fn argos_archive(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    if let Ok(path) = app
        .path()
        .resolve(ARGOS_ARCHIVE, tauri::path::BaseDirectory::Resource)
    {
        if path.exists() {
            return Ok(path);
        }
    }
    let dev = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join(ARGOS_ARCHIVE);
    if dev.exists() {
        return Ok(dev);
    }
    Err("安装包中缺少离线翻译模型，请重新安装 WaveReader".into())
}

fn argos_model_dir(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    let dir = app
        .path()
        .app_data_dir()
        .map_err(|e| format!("无法定位应用数据目录：{e}"))?;
    Ok(dir.join("argos").join("en_zh").join(ARGOS_MODEL_VERSION))
}

fn settings_view(current: &settings::Settings) -> SettingsView {
    SettingsView {
        engine: current.engine.clone(),
        target_language: current.target_language.clone(),
        sync_scroll: current.sync_scroll,
        has_deepl_key: settings::has_deepl_key(),
        llm_base_url: current.llm_base_url.clone(),
        llm_model: current.llm_model.clone(),
        has_llm_key: settings::has_llm_key(),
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
    let current = settings::load_settings(&dir);
    let next = settings::apply_save(&current, &input);
    settings::save_settings(&dir, &next)?;
    if let Some(key) = settings::changed_key(input.deepl_key.as_deref()) {
        settings::set_deepl_key(key)?;
    }
    if let Some(key) = settings::changed_key(input.llm_key.as_deref()) {
        settings::set_llm_key(key)?;
    }
    Ok(settings_view(&next))
}

#[tauri::command]
fn clear_deepl_key() -> Result<(), String> {
    settings::set_deepl_key("")
}

#[tauri::command]
fn clear_llm_key() -> Result<(), String> {
    settings::set_llm_key("")
}

#[tauri::command]
async fn test_engine_connection(
    app: tauri::AppHandle,
    state: State<'_, SidecarState>,
    engine: String,
    key: Option<String>,
    base_url: Option<String>,
    model: Option<String>,
) -> Result<Value, String> {
    if engine == "llm" {
        let current = settings::load_settings(&config_dir(&app)?);
        let resolved = settings::resolve_llm_connection_inputs(
            &current,
            base_url.as_deref(),
            model.as_deref(),
            key.as_deref(),
            settings::llm_key(),
        )?;
        let handle = state.handle();
        return tauri::async_runtime::spawn_blocking(move || {
            handle.call(
                "test_connection",
                serde_json::json!({
                    "engine": "llm",
                    "key": resolved.key,
                    "base_url": resolved.base_url,
                    "model": resolved.model,
                }),
            )
        })
        .await
        .map_err(|e| format!("sidecar 任务失败：{e}"))?;
    }
    if engine == ARGOS_ENGINE {
        let archive = argos_archive(&app)?.to_string_lossy().to_string();
        let model_dir = argos_model_dir(&app)?.to_string_lossy().to_string();
        let handle = state.handle();
        return tauri::async_runtime::spawn_blocking(move || {
            handle.call(
                "ensure_argos_model",
                serde_json::json!({ "archive": archive, "model_dir": model_dir }),
            )?;
            handle.call(
                "test_connection",
                serde_json::json!({
                    "engine": ARGOS_ENGINE,
                    "key": "",
                    "model_dir": model_dir,
                }),
            )
        })
        .await
        .map_err(|e| format!("sidecar 任务失败：{e}"))?;
    }
    if engine != "deepl" {
        return Err(format!("未知翻译引擎：{engine}"));
    }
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
    } else if current.engine == "llm" {
        settings::llm_key().unwrap_or_default()
    } else {
        String::new()
    };
    let cache_dir = translation_cache_dir(&app)?.to_string_lossy().to_string();
    let mut params = serde_json::json!({
        "path": path,
        "engine": current.engine,
        "target_language": current.target_language,
        "cache_dir": cache_dir,
        "key": key,
        "source_language": source,
    });
    if current.engine == ARGOS_ENGINE {
        params["argos_archive"] =
            serde_json::json!(argos_archive(&app)?.to_string_lossy().to_string());
        params["argos_model_dir"] =
            serde_json::json!(argos_model_dir(&app)?.to_string_lossy().to_string());
    } else if current.engine == "llm" {
        params["base_url"] = serde_json::json!(current.llm_base_url);
        params["model"] = serde_json::json!(current.llm_model);
    }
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
    let mut params = serde_json::json!({
        "path": path,
        "engine": current.engine,
        "target_language": current.target_language,
        "cache_dir": cache_dir,
    });
    if current.engine == ARGOS_ENGINE {
        params["argos_model_dir"] =
            serde_json::json!(argos_model_dir(&app)?.to_string_lossy().to_string());
    } else if current.engine == "llm" {
        params["model"] = serde_json::json!(current.llm_model);
    }
    let handle = state.handle();
    tauri::async_runtime::spawn_blocking(move || handle.call("translation_status", params))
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
    let mut params = serde_json::json!({
        "path": path,
        "destination": destination_string,
        "engine": current.engine,
        "target_language": current.target_language,
        "cache_dir": cache_dir,
        "translated_path": translated_path,
    });
    if current.engine == ARGOS_ENGINE {
        params["argos_model_dir"] =
            serde_json::json!(argos_model_dir(&app)?.to_string_lossy().to_string());
    } else if current.engine == "llm" {
        params["model"] = serde_json::json!(current.llm_model);
    }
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
            pick_pdfs,
            read_pdf,
            open_paper,
            get_settings,
            save_settings,
            clear_deepl_key,
            clear_llm_key,
            test_engine_connection,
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pdf_paths_returns_empty_when_dialog_cancelled() {
        assert!(pdf_paths(None).is_empty());
    }

    #[test]
    fn pdf_paths_returns_empty_for_empty_selection() {
        assert!(pdf_paths(Some(Vec::new())).is_empty());
    }

    #[test]
    fn pdf_paths_preserves_dialog_order() {
        let selected = vec![
            PathBuf::from("C:/papers/first.pdf"),
            PathBuf::from("C:/papers/second.pdf"),
            PathBuf::from("C:/papers/third.pdf"),
        ];
        assert_eq!(
            pdf_paths(Some(selected)),
            vec![
                "C:/papers/first.pdf",
                "C:/papers/second.pdf",
                "C:/papers/third.pdf",
            ]
        );
    }

    #[test]
    fn pdf_paths_keeps_non_ascii_and_space_paths() {
        let selected = vec![PathBuf::from("C:/论文 目录/第一篇 论文.pdf")];
        assert_eq!(
            pdf_paths(Some(selected)),
            vec!["C:/论文 目录/第一篇 论文.pdf"]
        );
    }
}
