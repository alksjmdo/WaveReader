# 04: Translation and export isolation across Paper Tabs

**What to build:** Enforce the v1.3 concurrency rules across Paper Tabs: one global generation and one global export at a time, progress and completion routed to the generating Paper Tab even when inactive, other tabs' generate buttons disabled while locked, generating tab cannot close, and per-tab cache checks stay isolated.

**Blocked by:** 03

**Status:** resolved

## Context

After card 03 the app has Paper Tabs, but generation/export were carried over from the single-tab implementation. Read `.scratch/v1.3-multi-paper-tabs/spec.md` “One global generation / export at a time” and “Notices/errors”. The Rust/sidecar RPC is serial and `translation-progress` events carry no tab identity, so a single global lock must gate generation; progress belongs to the generating tab.

## Deliverable

In `src/App.tsx` (and any small helpers in `src/lib/tabs.ts` if genuinely needed) + tests:

- **Single global generation lock:** at most one generation across all Paper Tabs. When active tab A is generating: switching to tab B is allowed and does not interrupt A; every other tab’s “生成译文” button is disabled with tooltip/hint such as `另一标签正在生成译文`; toolbar shows A’s state only when A is active; the Tab Bar still marks A as generating.
- **Progress and completion routed to the generating tab:** `translation-progress` updates only the generating Paper Tab’s progress state; its progress banner appears only when that tab is active. On completion/failure, update that tab (`translatedDoc`/`translatedPath`, view/page reset/scroll reset as existing, `genNotice`/`genError`, `generating=false`, `progress=null`) even if the user is currently on another tab; switching back shows the notice and translated content. The global lock is released regardless of success/failure.
- **Close guard for generating tab:** the generating tab cannot be closed via `×`, toolbar “关闭”, or `Ctrl+W` until generation finishes; its close control is disabled/titled `生成中…` and attempts are ignored (no confirmation). Other tabs remain closable while A generates.
- **Export single-flight:** exporting is globally single-flight and tied to the active Paper Tab’s `translatedPath`/`filePath`; while exporting, the export button is disabled; switching tabs during an export must not export the wrong Paper or write the notice into the wrong tab; completion notice/error stays on the tab that started it (or, if spec allowed only active, ensure the right tab owns it). Closing a non-exporting tab while export runs is fine.
- **Per-tab cache checks:** when multiple tabs are opened in sequence/batch, each tab’s `translation_status` lookup and cache-hit Translated Paper load resolve into that tab only (no cross-talk if one resolves after another tab was closed or opened); cache hit sets that tab’s notice and translated doc without forcing `view` away from Original. Closed tab’s late results are ignored.
- **Tests** (jsdom, mocked Tauri/pdfjs; use deferred promises to control timing): start generation in tab A, switch to B → B generate disabled, A still marked generating, progress banner shown only when A active; finish A while B active → A gets translated doc/notice, switching to A shows it; try close A while generating via ×/Ctrl+W → blocked; after completion close A succeeds; export while on active tab updates only that tab and disables while running; cache-status deferred result lands in its own tab and is ignored after close.
- Do not change Rust/sidecar/RPC; do not alter `PROMPT_VERSION` or cache identity.

## Acceptance

- [x] Only one generation runs globally; other tabs’ generate buttons disabled with hint while locked; switching tabs during generation allowed.
- [x] Progress/completion/errors attach to the generating tab even if inactive; lock released on success/failure.
- [x] Generating tab cannot close via ×/toolbar/Ctrl+W; other tabs can; after completion it closes normally.
- [x] Export is single-flight and attributed to the correct active tab; stale completion cannot leak into another tab.
- [x] Cache-hit lookup/load is per tab, isolated across tabs/closed tabs, and does not force the view away from Original.
- [x] New tests cover all above; `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `a92f6c7`（`App.tsx` 生成全局锁/进度归属/生成中禁关、导出单飞与归属、5 个 App 级 deferred 测试）；两轴 review 均 OK with notes（P2：导出锁 `exportInFlight`/`exportingTab`/`tab.exporting` 三处表示可收敛；导出中关闭发起标签后其他标签提示“另一标签正在导出译文”略误导；生成中进入 Compare View 与导出中关标签后的锁释放未单测）。
- 合入 `merge: land v1.3 card 04 (translation and export isolation)`。已知限制：导出中的标签允许关闭，全局锁保持到后端返回，迟到结果丢弃；`scripts/check.ps1` 全绿（vitest 59、cargo 28、pytest 250+1 skip）。
