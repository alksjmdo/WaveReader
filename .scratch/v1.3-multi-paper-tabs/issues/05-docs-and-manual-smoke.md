# 05: Docs and manual smoke for Multi-Paper Tabs

**What to build:** Document the Multi-Paper Tabs feature in `README.md`, run the full check, and record the manual smoke steps/results for the GUI.

**Blocked by:** 04

**Status:** resolved

## Context

`GLOSSARY.md` (**Paper Tab**, **Tab Bar**) and `docs/adr/0005-multi-paper-tabs.md` are already written; `.scratch/v1.3-multi-paper-tabs/spec.md` is the feature spec. README currently describes the reader as opening one Paper and lists features from v1.2.

## Deliverable

- Update `README.md` (Chinese user-facing copy, follow `GLOSSARY.md` terms — Paper Tab / Tab Bar, do not say “window/session/document” for a tab):
  - Feature list: multiple Paper Tabs in one window via the top Tab Bar; `+`/打开 PDF opens a multi-select picker; drag multiple PDFs at once; recent list opens/activates tabs; duplicate path activates existing tab; per-tab view/page/zoom/scroll/translated cache preserved; close `×`/`Ctrl+W` (ignored while that tab is generating) picks right/left neighbour or returns to empty state.
  - Concurrency note: only one translation generation/export runs at a time across tabs; you can switch tabs while one generates; other tabs’ generate buttons are disabled until it finishes; the generating tab cannot be closed.
  - Limits note: open tabs are not restored after restart (recent list max 10 remains); no tab cap / no automatic unloading, memory grows with open tabs; no drag reorder/context menu/multi-window.
  - Do not change old specs/ADRs; do not remove existing LLM/Argos/DeepL/Compare sections.
- Run `scripts/check.ps1` and fix any failures (worktree: create ignored `sidecar/.venv` + empty `src-tauri/sidecar-dist` if missing; never commit them).
- Manual smoke (GUI) is recorded in the card Comments and confirmed by the user/Router after merge: open three PDFs (one with cached Translated Paper) via picker/drag; switch tabs preserving view/page/zoom/scroll and cached translation; close middle tab then last tab → empty state; drop multiple files including a non-PDF → valid open + warning; start generating in one tab and switch away until completion; `Ctrl+W` closes active tab and is ignored while generating; duplicate path activates existing tab.
- Commit on your worktree branch; do not merge/push; do not edit `.scratch/` (Status/acceptance/comments are Router-owned).

## Acceptance

- [x] README documents Paper Tabs/Tab Bar, multi-select/drag open, per-tab state, close/Ctrl+W rules, single global generation/export, no restore/no cap limits, without contradicting GLOSSARY/ADR 0005.
- [x] `scripts/check.ps1` passes.
- [x] Manual smoke steps recorded for GUI verification (may be marked pending human, not faked).

## Comments

- Worker 实现 commit `8ffe736`（仅 README.md +11/-2），合入 `merge: land v1.3 card 05 (README multi-Paper Tabs)`；`scripts/check.ps1` 通过（vitest 59、cargo 28、pytest 250+1 skip）。
- 两轴 review 均 OK with notes（P2：README 第 8 行“最近打开…打开或激活”与空态才显示 recent 的实现略不符；“导出…对应当前 Paper Tab”建议改为“对应发起导出的 Paper Tab”；局部文案重复）。
- 待人工：用户 GUI 冒烟（多选/拖放开多标签、切换保留状态与缓存、关闭右/左邻与最后空态、多文件含非 PDF 警告、生成中切标签/禁关/Ctrl+W）。完成后勾 Manual smoke 并置 resolved。
- 用户已确认 GUI 冒烟通过；整支 `v1.3-multi-paper-tabs` feature 级两轴 review 均 OK with notes（无 P0/P1；P2：`pick_pdf` 死命令可删、recent 去重用 `normalizePathKey`、`tabSeqRef` 清理、滚动还原抽 hook、README 两处措辞、选择器失败 banner 归属、`tab.error` 死字段）。
