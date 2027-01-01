# 08: Keep identifier-like table cells (model/architecture names) untranslated

**What to build:** Add an identifier guard in `sidecar/wavreader_sidecar/classify.py` so table cells that are model/architecture names (e.g. `ResNet 18`, `ResNet 50 + CBAM`, `ResNet 18 + GAM (gc*)`, `MobileNet V2 + SE`, `ResNet 18†`) are left untouched, while table headers (`Architecture`, `Parameters`, `FLOPs`, `Top-1 Error (%)`, `Top-5 Error (%)`) and normal prose stay translatable.

**Blocked by:** none

**Status:** ready-for-agent

## Context

After cards 06/07/07-fix, table cells are individual `TextBlock`s in their own columns. On GAM_Attention.pdf the LLM expanded acronyms inside first-column cells (`ResNet 50 + CBAM` → `ResNet 50 + 卷积块注意力模块（CBAM）`, `ResNet 18 + GAM (ch*sp)` → `ResNet 18 + GAM（通道*）`), which is longer than the column width, got shrunk to 6pt and clipped with orange markers (7 clipped cells on pages 3–5). Model/architecture names should stay in the source language per the prompt rule ("names without an established translation stay in the source language"); skipping them deterministically prevents expansion, clipping, and `ch`→`通道` corruption.

## Deliverable

- In `classify.py`, add a guard (e.g. `looks_like_identifier(text)`) used by `is_translatable`, matching short ASCII model/architecture identifiers:
  - `ResNet 18`, `ResNet 18†`, `ResNet 50`, `ResNet 50 + SE`, `ResNet 50 + CBAM`, `ResNet 18 + GAM (gc*)`, `ResNet 18 + GAM (ch*sp)†`, `MobileNet V2`, `MobileNet V2 + SE`, `MobileNet V2 + CBAM`
  - Must NOT match: `Architecture`, `Parameters`, `FLOPs`, `Top-1 Error (%)`, `Top-5 Error (%)`, normal prose sentences.
  - Suggested heuristic: short ASCII (≤40 chars), no sentence punctuation (`.:;!?`), and either contains `+` or begins with a model token followed by an optional letter+number (`ResNet 18`, `MobileNet V2`) with only identifier symbols/acronyms/parenthetical short codes after it; no lowercase English words of length ≥3 outside the leading model token / parentheses. Keep named constants and document the rule.
- Unit tests in `sidecar/tests/test_classify.py`: the positive/negative list above (table-driven); verify prose containing model names is still translatable; keep existing tests passing.
- Run `scripts/check.ps1` (worktree: create ignored `sidecar/.venv` + empty `src-tauri/sidecar-dist` if missing; never commit them). Commit on your worktree branch; no merge/push; do not edit `.scratch/`.

## Acceptance

- [ ] Identifier-like table cells listed above are not translatable (left untouched, no LLM call).
- [ ] Table headers (`Architecture`, `Parameters`, `FLOPs`, `Top-1 Error (%)`, `Top-5 Error (%)`) and normal prose remain translatable.
- [ ] New unit tests cover positive/negative cases; `scripts/check.ps1` passes.
