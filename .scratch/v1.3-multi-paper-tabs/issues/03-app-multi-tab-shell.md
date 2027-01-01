# 03: App multi-Paper Tab shell

**What to build:** Refactor the reader UI so the app holds a list of Paper Tabs with a browser-style Tab Bar at the top, opens PDFs as new tabs (multi-select picker, multi-file drop, recent list, dedupe), keeps each tab's reading state, and closes tabs with right-then-left neighbour selection or returns to the empty state.

**Blocked by:** 01, 02

**Status:** resolved

## Context

Read `GLOSSARY.md` (**Paper Tab**, **Tab Bar**), `docs/adr/0005-multi-paper-tabs.md`, and `.scratch/v1.3-multi-paper-tabs/spec.md` “Fixed decisions”. Use the pure helpers from `src/lib/tabs.ts` (card 01) and `pickPdfs()` from `src/lib/paper.ts` (card 02). Today `App.tsx` has one set of `useState` fields for one Paper, `loadFromPath` replaces everything, drag-drop only uses `payload.paths[0]`, and `openDialog` uses `pick_pdf`.

## Deliverable

1. **`src/components/PaperTabs.tsx`** (presentational Tab Bar) + `PaperTabs.test.tsx`:
   - Props for ordered tabs `{ id, fileName, path, generating }`, `activeId`, `onSelect(id)`, `onClose(id)`, `onAdd()`.
   - Renders above the toolbar; visible whenever there is ≥1 tab; tab shows filename (truncated), full path as `title`, active state, generating indicator/text when generating, close `×` button; trailing `+` button (`aria-label` e.g. “打开 PDF”).
   - Close `×` is disabled (or ignored) for a tab that is generating, with a `生成中…` title. `+` calls `onAdd`.
   - Unit tests for rendering, active class/aria, select/close/add callbacks, generating indicator and disabled close.

2. **`src/App.tsx` refactor** (and `src/App.css`):
   - State: ordered Paper Tabs + active id (via `src/lib/tabs.ts`) where each tab owns its Paper state: `path`, `originalDoc` / `translatedDoc` / `translatedPath`, `view`, `page`, `scale`, per-pane scroll positions, `paperInfo`/`analysisError`, `loading`, `generating`/`exporting` flags, per-tab `genNotice`/`genError`/`error`. Global state remains: settings, recent list (max 10 in `localStorage`), `syncScroll`, `settingsOpen`, `dragActive`, active tab id, transient global multi-drop warning.
   - Switching tabs restores view mode, page, zoom, scroll positions (save scrollTop for both panes on switch; restore after the active tab renders), loaded Original/Translated Paper, and notices. You may render only the active tab's panes; destroy/deactivate nothing on switch. Clean up PDF tasks only when closing a tab.
   - Tab Bar rendered at the very top (above `header.toolbar`); toolbar’s file-name text is no longer duplicated (Tab Bar shows active filename) while toolbar buttons (打开 PDF / 设置 / 生成译文 / 导出译文 / view toggle / nav / zoom / 关闭) remain. “关闭” closes the active tab; `打开 PDF` and Tab Bar `+` call `pickPdfs()` and open each returned path as a tab.
   - Drag-drop `onDragDropEvent` `drop` uses **all** `payload.paths` in order; non-PDF/unreadable paths are skipped and summarised in one global transient warning banner (`N 个文件无法打开：…`, dismissible); if at least one opens, open the valid tabs; if none opens, keep existing tabs (and in empty state show global error). Toolbar open failures use the global error banner.
   - Recent list: click opens/activates a tab (same dedupe/normalization rules). Opening a path already open activates its existing tab without reloading.
   - Close (`×` on active tab, toolbar “关闭”, `Ctrl+W`): closes the active tab using `closeTab` neighbour rule; destroys that tab's `original`/`translated` PDF tasks; increments a per-tab sequence so its late async results (`read_pdf`, `open_paper`, `translation_status`, translated load) are ignored; closing the last tab shows the existing empty state (welcome + recent). Ignore `Ctrl+W` (and do not close) when the active tab is generating; prevent default while handled. No confirmation dialog.
   - Per-tab errors/notices (`error`, `analysisError`, `genError`, `genNotice`, progress) render only for the active tab; they persist across switches. Global warning banner separate.
   - Existing single-tab behaviours must still work: open, text analysis badge, cache-status check + auto-load cached Translated Paper (without switching view), generate translation, export, switch original/translated/compare, page nav, zoom, compare sync scroll, settings modal, drag overlay. Generation/export wiring can start from the existing single-tab logic; card 04 tightens global single-flight and cross-tab isolation.
   - Note in code/README not needed here; no Rust or sidecar changes.

3. **Tests:** extend with jsdom tests (mock `@tauri-apps/api/core`, `@tauri-apps/api/event`, `@tauri-apps/api/webview`, `./lib/pdf` with fake PDFDocumentProxy) for at least: multi-tab open (multiple paths from `pickPdfs` and from drop), duplicate path activates existing tab without reloading, switching tabs preserves view/page/scale, close active picks right/left and closing last shows empty state, non-PDF drop warning skipped while valid tabs open, recent click activates existing/new tab. Keep existing tests passing.

## Acceptance

- [x] Tab Bar renders above toolbar when ≥1 tab (including one tab), with active filename, full-path tooltip, generating indicator, close ×, `+`; horizontal overflow handled in CSS.
- [x] Toolbar “打开 PDF”, Tab Bar `+`, multi-file drop, and recent clicks open/activate tabs; never replace the current Paper; duplicate path activates existing tab.
- [x] Switching tabs restores view, page, scale, scroll positions, loaded Translated Paper and per-tab notices/errors.
- [x] Closing activates right neighbour else left, or returns to empty state after the last tab; tab PDF tasks destroyed; late results ignored; `Ctrl+W` closes active tab except while generating.
- [x] Multi-file drop skips non-PDF/unreadable files with one global warning; all-fail leaves tabs unchanged.
- [x] New component/app tests cover the above; `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `9ad75a7`（App 多标签壳 + PaperTabs 组件 + 658 行 App 测试），合入 `40444a3`。
- 两轴 review：Spec OK with notes；Standards 报的“缺全局生成/导出互斥锁”属于拆卡时划给卡片 04 的范围（本卡只要求基本挂接与字段预留），合并在 04 解决。
- Review 发现 P1：固定 120ms 滚动还原在真实 WebView 下会被 canvas 异步布局钳回 0。修复 worker commit `e00c8c6`（RestoreSession + rAF 循环至布局生效/2s 上限、按 pane 释放锁、key 重建 pane、新增延迟译文滚动测试），合入 `merge: fix v1.3 card 03 scroll restore and aria label`；同时修正 `PaperTabs` `aria-label` 为中文。
- 备注：recent 列表仅在零标签空态显示（点击即新开标签），已有标签时的重复路径激活由选择器/拖放覆盖验证；旧 `activeTab.error` 字段目前保留未用。
