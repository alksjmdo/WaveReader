use base64::{engine::general_purpose::STANDARD, Engine as _};

#[tauri::command]
fn pick_pdf() -> Result<Option<String>, String> {
    let file = rfd::FileDialog::new()
        .add_filter("PDF", &["pdf"])
        .pick_file();
    Ok(file.map(|p| p.to_string_lossy().to_string()))
}

#[tauri::command]
fn read_pdf(path: String) -> Result<String, String> {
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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .invoke_handler(tauri::generate_handler![pick_pdf, read_pdf])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
