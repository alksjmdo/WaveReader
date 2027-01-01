# Multiple Paper Tabs in one window

v1.3 lets WaveReader keep several **Papers** open at once as **Paper Tabs** in one window. v1 and v1.2 opened one Paper at a time: choosing another replaced the current Paper and dropped its view state. The new model keeps one Paper per Paper Tab (Original, Translated Paper, view mode, page, zoom, scroll position, notices), lists them in a browser-style **Tab Bar** above the toolbar, and shares settings, the recent list, and the single translation/export pipeline across tabs.

## Considered Options

- **In-app Paper Tabs in one window** (chosen): matches browser habits, keeps the existing single-window Tauri shell and sidecar untouched, and localises the change to the React state model plus a multi-select file dialog. Each Paper Tab is one Paper; the Tab Bar is shown whenever at least one Paper Tab is open, including a single tab.
- **Multiple OS windows** (rejected for v1.3): each window would need its own Paper state and window lifecycle, settings refresh, and sidecar routing; more moving parts than the benefit for personal reading.
- **Side-by-side multiple Papers in one view** (rejected): only fits two Papers, competes with Compare View for space, and blurs the one-Paper-per-Tab model.
- **Restore open Paper Tabs across restarts** (deferred): start-up would have to reload several large PDFs and report per-file failures before the window is useful; the recent list (10 entries) remains the only persistence for now.
- **Lazy eviction / hard tab cap** (deferred): an automatic cap or unloading inactive PDFs adds resource heuristics that are not needed yet; memory grows with open Paper Tabs and that is accepted for v1.3.

## Decisions

- One window, one **Tab Bar** above the toolbar: filename + close `×` + active state, full path on hover, generating indicator on the generating Paper Tab, horizontal overflow scrolling, and a trailing `+` button that opens the same multi-select picker as the toolbar's “打开 PDF”. No tab reorder, context menu, pin, or duplicate Paper Tabs.
- A **Paper Tab** owns the Paper's state: path, Original document, Translated Paper document/path, view mode (`original` / `translated` / `compare`), current page, zoom, scroll positions of both panes, paper analysis status, loading state, generating state, and its own notices/errors. Switching tabs restores that state. Settings (engine, Target Language, Compare View sync) and the recent list stay global.
- Opening always adds or activates a tab, never replaces the current one. Both the toolbar button and `+` open a multi-select picker (`pick_pdfs`); a drop opens every PDF path in order; recent-list clicks open/activate a tab. A path already open activates its existing tab instead of loading a second copy (path key normalised, case-insensitive on Windows). A multi-file drop that includes non-PDF or unreadable files opens the valid ones and reports the skipped files in a global transient warning; if none can open, the existing tabs are unchanged.
- Closing (tab `×` or `Ctrl+W`) closes the active Paper Tab and activates its right neighbour, otherwise its left neighbour; closing the last Paper Tab returns to the empty state. Closing destroys that tab's PDF documents and ignores late async completions. There is no unsaved-changes prompt. A Paper Tab that is currently generating cannot be closed until generation finishes.
- Translation/export concurrency stays global: at most one generation and one export at a time, because the sidecar RPC is serial and progress events are unscoped. While a generation runs in one Paper Tab the user may switch tabs, read pages, and compare; other tabs' “生成译文” buttons are disabled. Progress and completion belong to the generating Paper Tab (even if it is not active); cache-status checks and cache-hit loading happen per Paper Tab.
- Errors/notices for opening, paper analysis, generation, and export belong to their Paper Tab and are shown only when that tab is active. Multi-file drop warnings and empty-state open failures are global banners.
- `v1.2`'s in-place Translated Paper rebuild and cache identity are unchanged. `PROMPT_VERSION` stays `v1`; no sidecar change is needed for multi-tab reading.

## Consequences

- `App.tsx` moves from one set of `useState` paper fields to a tab collection plus an active tab; pure tab-state rules (add, activate, dedupe, close-neighbour, update) live in `src/lib/tabs.ts` with unit tests.
- Rust gains a `pick_pdfs` command (multi-select); the old `pick_pdf` command can remain as a thin wrapper/alias until no caller uses it. Drag-drop consumes all `payload.paths`.
- Only one generation can run at a time; `Ctrl+W` closes the active Paper Tab (ignored while it is generating) and prevents the default close.
- Memory grows with the number of open Paper Tabs because each keeps its Original and Translated Paper documents loaded; closing a tab releases them.
- No change to the local issue tracker, sidecar protocol, or `scripts/check.ps1` stages beyond added unit tests.
