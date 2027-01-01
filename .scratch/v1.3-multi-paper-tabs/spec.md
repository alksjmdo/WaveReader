# v1.3 — Multi-Paper Tabs

Let WaveReader keep several **Papers** open at once as **Paper Tabs** in a single window, switching between them through a **Tab Bar**, instead of replacing the current Paper when another is opened. Vocabulary is in `GLOSSARY.md` (**Paper Tab**, **Tab Bar**); decisions and rejected alternatives in `docs/adr/0005-multi-paper-tabs.md`.

## Fixed decisions

- **Single window, one Tab Bar.** Browser-style Tab Bar at the very top, above the existing toolbar; shown whenever at least one Paper Tab is open (including a single tab). Each tab shows the Paper filename (`baseName`), a close `×`, an active state, and a generating indicator while that Paper Tab is generating (tooltip “生成中”); hovering shows the full path. Many tabs scroll horizontally; each tab truncates long names. A trailing `+` button opens the same picker as the toolbar “打开 PDF”. No drag reorder, context menu, pin, duplicate-tab action, or multi-window / side-by-side Paper view.
- **Paper Tab owns its reading state.** Per Paper Tab: path, filename, Original PDF document, Translated Paper document and path, view mode (`original` / `translated` / `compare`), current page, zoom scale, scroll positions of the Original and Translated panes, paper analysis (`PaperInfo` / pending / error), loading flag, generating flag, export flag, and per-tab notices/errors. Switching tabs restores page, zoom, view, scroll position, and loaded translations. Settings (`engine`, `target_language`, `sync_scroll`) and the recent list (`localStorage`, max 10) are global. Empty state (welcome + recent) is shown only when zero Paper Tabs are open.
- **Opening always adds or activates a Paper Tab.** Toolbar “打开 PDF” and Tab Bar `+` open a **multi-select** PDF file dialog (`pick_pdfs`, PDF filter, preserves dialog order). Drag-and-drop opens all dropped PDF paths in payload order. Clicking a recent item opens/activates a tab. A path already open (normalised: separators normalised; case-insensitive on Windows) activates that existing tab instead of reloading. Opening a new path while tabs exist never replaces the active tab. Multi-file drops with non-PDF/unreadable files: valid PDFs open as tabs, skipped files are summarised in one global transient warning banner (`N 个文件无法打开：…`, dismissible); if none succeed, existing tabs stay unchanged (and with zero tabs open, the error shows in the global empty-state error banner).
- **Closing.** Close `×` or `Ctrl+W` closes the active Paper Tab and activates its right neighbour when present, otherwise its left neighbour; closing the last Paper Tab returns to the empty state. Closing destroys that tab's PDF documents/tasks and ignores its late async completions. No unsaved confirmation. A Paper Tab that is currently generating cannot be closed (close control disabled or ignored with a “生成中…” title, and `Ctrl+W` is ignored) until generation completes. `Ctrl+W` prevents the default close while handled; no other tab shortcuts.
- **One global generation / export at a time.** The sidecar RPC is serial and `translation-progress` events carry no tab identity, so a single global lock gates generation and export. While one Paper Tab generates, the user may switch tabs, change pages, zoom, and use Compare View; the generating Paper Tab keeps its generating state and progress; its progress banner and completion notice/error appear on that Paper Tab (even if it is not active when it finishes). “生成译文” on all other Paper Tabs is disabled with a “另一标签正在生成译文” hint while the lock is held. Export is likewise globally single-flight and tied to the active Paper Tab's Translated Paper. Cache-status lookup and cache-hit loading happen per Paper Tab on open; a cache hit loads the Translated Paper into that tab without forcing the view away from Original (existing “已找到本地译文，可切换到“译文”查看” notice).
- **Notices/errors.** Opening/paper-analysis/generation/export errors and notices belong to their Paper Tab, are shown only when that tab is active, and persist across tab switches until dismissed/replaced. Multi-file drop warnings and empty-state open failures use the global banner. Closing a tab discards its notices.
- **No persistence, no cap, no eviction.** Restart starts at the empty state; the recent list remains the only persisted list. No maximum number of Paper Tabs and no automatic unloading of inactive tabs; closing releases their documents. Memory growth with many large open tabs is accepted for v1.3.
- **No backend/sidecar changes beyond `pick_pdfs`.** `read_pdf`, `open_paper`, `translation_status`, `generate_translation`, `export_translated_paper`, Rust settings, sidecar RPC, `PROMPT_VERSION` (`v1`), and cache identity stay unchanged.

## Out of scope

- Multiple OS windows, side-by-side multiple Papers, moving a tab between windows.
- Tab reorder/drag, context menu, pinning, duplicate tabs, tab search.
- Session/workspace restore across restarts, lazy eviction, memory cap, tab count cap.
- Per-tab settings or per-tab Translation Engine configuration.
- Parallel generation/export queues across tabs.
- Keyboard shortcuts beyond `Ctrl+W`; opening via OS file association / argv.

## Success criteria

- Opening several PDFs through the picker (`pick_pdfs`), drag-and-drop (multiple files), or the recent list creates/activates Paper Tabs without replacing existing ones; duplicate paths activate the existing tab.
- Switching Paper Tabs restores each tab's view mode, page, zoom, scroll position, loaded Translated Paper, and notices; settings and recent list stay global.
- Closing a tab activates the right/left neighbour, or returns to the empty state after the last tab; closing destroys that tab's PDF documents; multi-file drops with invalid files open the valid ones and show one global warning.
- While one Paper Tab generates, switching tabs is allowed, progress/completion stay on the generating tab, other tabs' generate buttons are disabled, and the generating tab cannot be closed; only one generation/export runs at a time.
- `scripts/check.ps1` passes (TypeScript typecheck, vitest, cargo fmt/test, sidecar pytest).
- Manual smoke: open three PDFs (one with cached Translated Paper), switch tabs preserving page/zoom/view/scroll, close middle/last tabs, drop multiple files including a non-PDF, start generating in one tab and switch away until completion, `Ctrl+W` close active tab.
