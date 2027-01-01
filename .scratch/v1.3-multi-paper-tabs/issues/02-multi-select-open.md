# 02: Multi-select PDF picker command

**What to build:** Add a Rust `pick_pdfs` Tauri command that lets the user select several PDFs at once, and a typed TypeScript wrapper for it, without breaking the existing single-file `pick_pdf` caller.

**Blocked by:** none

**Status:** resolved

## Context

`src-tauri/src/lib.rs` currently exposes `pick_pdf() -> Result<Option<String>, String>` via `rfd::FileDialog::pick_file()`, and `App.tsx` calls it. v1.3 needs multi-select open from both the toolbar button and the Tab Bar `+` (`spec.md` “Opening always adds or activates a Paper Tab”).

## Deliverable

Rust (`src-tauri/src/lib.rs`):
- Keep the existing `pick_pdf` command unchanged so the current frontend still compiles/works until card 03 switches callers.
- Add `#[tauri::command] fn pick_pdfs() -> Result<Vec<String>, String>`: `rfd::FileDialog::new().add_filter("PDF", &["pdf"]).pick_files()`; cancelled/`None` returns `Ok(vec![])`; selected paths are converted with `to_string_lossy().to_string()` in dialog order.
- Extract a pure helper (e.g. `fn pdf_paths(paths: Option<Vec<PathBuf>>) -> Vec<String>`) used by the command so the order/empty/conversion behaviour is unit-tested in `#[cfg(test)]` in `lib.rs`: `None` → empty vec, `Some(vec![])` → empty vec, multiple paths preserve order, non-ASCII/space path survives.
- Register `pick_pdfs` in `tauri::generate_handler![...]` alongside existing commands.

TypeScript (`src/lib/paper.ts` + `src/lib/paper.test.ts`):
- Add `export function pickPdfs(): Promise<string[]> { return invoke<string[]>("pick_pdfs"); }`. Do not remove `pick_pdf`-related files/usage in App yet.
- `src/lib/paper.test.ts` (vitest, mock `@tauri-apps/api/core` `invoke`) verifies `pickPdfs` calls `invoke("pick_pdfs")` and returns the mocked `string[]`, including empty array.
- Do not edit `App.tsx` or CSS in this card.

## Acceptance

- [x] `pick_pdfs` command exists, is registered, supports multi-select with the PDF filter, returns paths in dialog order, and returns `[]` on cancel.
- [x] Pure path helper has Rust unit tests (None/empty/order/non-ASCII).
- [x] `pickPdfs()` wrapper exists in `src/lib/paper.ts` with a vitest test; old `pick_pdf` still works.
- [x] `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `5a24883`；两轴 review 均 OK with notes（P2：路径字符串化重复、`pdf_paths` 命名、pick_pdf 封装可统一）。合入 `merge: land v1.3 card 02 (multi-select picker)`，check.ps1 通过。
