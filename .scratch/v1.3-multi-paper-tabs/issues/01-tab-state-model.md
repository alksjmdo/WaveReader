# 01: Paper Tab state model

**What to build:** A pure TypeScript model for the ordered list of Paper Tabs and the active tab, so opening/activating/deduplicating/closing tabs is deterministic and unit-tested before `App.tsx` is refactored.

**Blocked by:** none

**Status:** resolved

## Context

v1.3 introduces **Paper Tabs** and a **Tab Bar** (`GLOSSARY.md`, `docs/adr/0005-multi-paper-tabs.md`, `.scratch/v1.3-multi-paper-tabs/spec.md`). Today `App.tsx` holds a single Paper's state in `useState`; opening another path replaces it. Start by extracting the tab-list rules into a pure module with no React/DOM/Tauri dependency, so later cards can consume it.

## Deliverable

Create `src/lib/tabs.ts` and `src/lib/tabs.test.ts` (vitest).

- `normalizePathKey(path: string): string` — normalised key for duplicate detection: trim, convert `\` to `/`, collapse duplicate separators, strip trailing separator (except root), lowercase (v1.3 targets Windows; case-insensitive comparison). Keep a short comment explaining the Windows assumption.
- A generic tab record shape usable by `App.tsx` later, e.g. `export interface PaperTabBase { id: string; path: string; fileName: string; }` plus a state shape `{ tabs: T[]; activeId: string | null }` (generic `T extends PaperTabBase`).
- Pure helpers (names may be adjusted if documented clearly):
  - `addOrActivateTab(state, tab)` → if a tab with the same `normalizePathKey(path)` exists, return it as active without adding; otherwise append the new tab at the right end and make it active. Return enough info for the caller to know whether it was activated or added.
  - `activateTab(state, id)` → active tab changes if `id` exists; unknown id leaves state unchanged.
  - `updateTab(state, id, updater)` → replaces only that tab's data, returns new state (immutably).
  - `closeTab(state, id)` → removes the tab; if it was active, activates its right neighbour when present else its left neighbour; if it was not active, keeps `activeId`; closing the last tab yields `{ tabs: [], activeId: null }`; unknown id leaves state unchanged.
  - `findTabByPath(state, path)` → tab or `undefined` using `normalizePathKey`.
  - Any helper needed for the generating-tab close guard can stay in `App.tsx`; do not put PDF/document objects in this module.
- Unit tests cover: append order + activate; dedupe on path case and slash differences activates existing and does not change length; activate unknown id; update immutability; close active picks right neighbour, then left when closing rightmost; close inactive preserves active; close last empties; close unknown id; `normalizePathKey` cases.
- Do not edit `App.tsx`, Rust, or other components in this card.

## Acceptance

- [x] `src/lib/tabs.ts` is pure (no React/Tauri/DOM imports) and exposes the helpers above.
- [x] Duplicate paths (case-insensitive, slash-normalised) activate the existing tab instead of adding another.
- [x] Closing chooses right neighbour else left; last close yields empty state with `activeId: null`.
- [x] Unit tests cover all listed cases; `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `f8283ad`；两轴 review（Standards OK with notes：P2 命名/重复查找/注释；Spec OK 无 finding）。合入 `merge: land v1.3 card 01 (Paper Tab state model)`，check.ps1 通过。
