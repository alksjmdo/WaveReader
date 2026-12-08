use std::path::{Path, PathBuf};

pub fn default_file_name(original: &Path, target_language: &str) -> String {
    let stem = original
        .file_stem()
        .and_then(|value| value.to_str())
        .unwrap_or("translated");
    format!("{stem}.{target_language}.pdf")
}

pub fn pdf_destination(chosen: PathBuf) -> PathBuf {
    match chosen.extension().and_then(|value| value.to_str()) {
        Some(extension) if extension.eq_ignore_ascii_case("pdf") => chosen,
        _ => chosen.with_extension("pdf"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_export_after_original_and_target() {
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
    fn names_export_without_original_extension() {
        assert_eq!(
            default_file_name(Path::new("noext"), "en"),
            "noext.en.pdf"
        );
    }

    #[test]
    fn appends_pdf_when_destination_has_no_extension() {
        assert_eq!(
            pdf_destination(PathBuf::from("exported")),
            PathBuf::from("exported.pdf")
        );
    }

    #[test]
    fn replaces_a_non_pdf_extension() {
        assert_eq!(
            pdf_destination(PathBuf::from("exported.txt")),
            PathBuf::from("exported.pdf")
        );
    }

    #[test]
    fn keeps_an_existing_pdf_extension() {
        assert_eq!(
            pdf_destination(PathBuf::from("exported.PDF")),
            PathBuf::from("exported.PDF")
        );
    }
}
