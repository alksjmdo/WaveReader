use std::fs;
use std::path::Path;

pub fn default_file_name(source: &Path, target_language: &str) -> String {
    let stem = source
        .file_stem()
        .and_then(|value| value.to_str())
        .unwrap_or("translated");
    format!("{stem}.{target_language}.pdf")
}

pub fn export(translated: &Path, destination: &Path) -> Result<(), String> {
    let bytes = fs::read(translated).map_err(|e| format!("无法读取译文缓存：{e}"))?;
    fs::write(destination, bytes).map_err(|e| format!("无法写入文件：{e}"))
}

#[cfg(test)]
mod tests {
    use std::fs;
    use std::path::{Path, PathBuf};

    use super::*;

    fn temp_dir(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "wavreader-export-{}-{}",
            tag,
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn read(path: &Path) -> Vec<u8> {
        fs::read(path).unwrap()
    }

    #[test]
    fn names_export_after_source_and_target() {
        assert_eq!(
            default_file_name(Path::new("paper.pdf"), "zh-CN"),
            "paper.zh-CN.pdf"
        );
    }

    #[test]
    fn keeps_dotted_stem_when_naming_export() {
        assert_eq!(
            default_file_name(Path::new("/docs/draft.v2.pdf"), "ja"),
            "draft.v2.ja.pdf"
        );
    }

    #[test]
    fn names_export_without_source_extension() {
        assert_eq!(
            default_file_name(Path::new("noext"), "en"),
            "noext.en.pdf"
        );
    }

    #[test]
    fn copies_cached_translation_to_destination() {
        let dir = temp_dir("copy");
        let translated = dir.join("translated.pdf");
        let destination = dir.join("exported.pdf");
        fs::write(&translated, b"%PDF-1.4 cached").unwrap();

        export(&translated, &destination).unwrap();

        assert_eq!(read(&destination), b"%PDF-1.4 cached");
        assert_eq!(read(&translated), b"%PDF-1.4 cached");
    }

    #[test]
    fn reports_clear_error_when_destination_is_unwritable() {
        let dir = temp_dir("unwritable");
        let translated = dir.join("translated.pdf");
        let destination = dir.join("missing-folder").join("exported.pdf");
        fs::write(&translated, b"%PDF-1.4 cached").unwrap();

        let error = export(&translated, &destination).unwrap_err();

        assert!(error.contains("无法写入文件"), "{error}");
    }
}
