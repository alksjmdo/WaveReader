# 06: Classifier fidelity — prose with math, displayed equations, tiny figure labels

**What to build:** Tighten `sidecar/wavreader_sidecar/classify.py` so real prose with inline math is translated, standalone equations and numeric table cells are left untouched, and tiny figure-internal labels are skipped.

**Blocked by:** none

**Status:** resolved

## Context

Real-LLM smoke on `GAM_Attention.pdf` (6 pages, v1.2) exposed classifier problems:

- `looks_like_formula` returns `True` for **any** block containing a character in `MATH_SYMBOLS`. Three normal English paragraphs were skipped wholesale because they contain `×` (`224×224`, `4 × 10−4`) or the math symbol in the "Our objective…" paragraph. Prose with occasional math must stay translatable.
- The standalone equation block `F2 = Mc(F1) ⊗F1 / (1) / F3 = Ms(F2) ⊗F2 / (2)` is currently translatable (`⊗` is not in `MATH_SYMBOLS`/`MATH_OPERATORS`); it was sent to the LLM and got mangled/clipped. It must be classified as a formula and left untouched.
- Table cells that are numbers/units (`11.69M`, `1.82G`, `30.91`, `11.12`, row markers like `(1)`) are currently translatable. Once card 07 splits table cells into per-cell blocks, these must stay untouched/unredacted so columns keep their values and no LLM call is wasted on them.
- Tiny figure-internal text blocks (`font_size` 4.4–7.3: `Channel Attention`, `Spatial Attention`, `permutation`, `7x7 Conv`) were sent through rebuild, overwriting/clipping inside figures. Skip blocks with `font_size < 8.0` (figure labels / microtext).

Relevant files: `sidecar/wavreader_sidecar/classify.py`, `sidecar/wavreader_sidecar/paper.py` (`TextBlock` fields: `font_size`, `text`, `fonts`), existing `sidecar/tests/test_classify.py` (if present; otherwise create it).

## Deliverable

- In `classify.py` (only this module for production code; do not edit `paper.py`, `rebuild.py`, `translate.py`):
  - Rework `looks_like_formula(text)`: short standalone formula blocks (math density / operator count rules) → True; long prose blocks containing isolated `×`, `−`, `≤`, etc. → False. Add `⊗` (and common relations/ops needed by the equation above) so the displayed equation block is detected. Keep `looks_like_citation` behaviour for pure integers unchanged.
  - Add a numeric/unit-only guard so cells like `11.69M`, `1.82G`, `30.91`, `11.12`, `3.51M`, `0.31G`, `(1)`, `4 × 10−4`-like tokens (pure numbers with optional unit suffix `%`, `M`, `G`, `K`, `B`, parentheses/signs) are not translatable. Do not over-match model names like `ResNet 18` or prose sentences.
  - `is_translatable` returns False when `block.font_size < 8.0`.
- Unit tests in `sidecar/tests/test_classify.py` covering:
  - the three GAM prose samples above are translatable;
  - the displayed equation block is a formula;
  - numeric/unit-only cells are not translatable while `ResNet 18`, `Architecture`, normal prose remain translatable;
  - tiny (`< 8pt`) blocks are not translatable, 8pt+ normal blocks are.
- Run `scripts/check.ps1` and fix anything it reports (in a worktree, create `sidecar/.venv` and an empty `src-tauri/sidecar-dist` first if missing — both are ignored; never commit them).
- Commit on your worktree branch; do not merge or push; do not edit `.scratch/` (Status/acceptance are Router-owned).

## Acceptance

- [x] Prose containing inline math symbols (`×`, `−`, `≤`, …) is translatable; the GAM sample paragraphs no longer get skipped.
- [x] Standalone equations (including `⊗`) are classified as formulas and left untouched.
- [x] Numeric/unit-only table cells are not translatable; model-name cells and prose remain translatable.
- [x] Blocks with `font_size < 8.0` are not translatable (figure labels untouched).
- [x] New unit tests cover the above; `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `18724ba`；两轴 review 均 OK with notes（P2：常量重复/未命名阈值、数字千分位未匹配等）。合入 `ba73bcb`，`scripts/check.ps1` 通过（sidecar 227 passed / 1 skipped，含同时合入的 07）。
- 真实 GAM 冒烟验证：3 段含 `×`/`−` 的正文已译；`⊗` 公式块保留原文；数值/单位单元格不动；4.4–7.3pt 图内标签不再改写。
