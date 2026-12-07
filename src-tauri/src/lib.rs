mod sidecar;

use base64::{engine::general_purpose::STANDARD, Engine as _};
use serde_json::Value;
use tauri::{Manager, State};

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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .manage(SidecarState::new())
        .invoke_handler(tauri::generate_handler![pick_pdf, read_pdf, open_paper])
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
