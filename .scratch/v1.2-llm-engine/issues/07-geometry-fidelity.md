# 07: Rebuild geometry fidelity — visual lines, table cells, font-size preservation

**What to build:** Fix text-block extraction and in-place rebuild geometry so section headings are not clipped, table columns keep their positions, and the original font size is preserved whenever the translation fits with line-height tolerance.

**Blocked by:** none

**Status:** resolved

## Context

Real-LLM smoke on `GAM_Attention.pdf` (6 pages, v1.2) exposed layout bugs in `paper.py` + `rebuild.py`:

- **Headings clipped to `2…` / `3…` / `4…` / `4.1…` + orange marker.** PyMuPDF `get_text("dict")` emits the section number (`2`) and title (`Related Works`) as two separate `line` entries in one block whose bbox is only one line tall (12pt). `_text_block` joins them with `\n`, so the translation `2\n相关工作` needs two lines in a 12pt box → shrinks to nothing and clips.
- **Table cells collapsed and clipped.** Table rows/cells also arrive as many same-baseline `line` entries inside one block (e.g. header `Architecture | Parameters | FLOPs | Top-1 Error (%) | Top-5 Error (%)` all at y≈177; each data row at y≈193…). The whole table segment becomes one block; the translation is wrapped inside the whole-table bbox → all text piles into column 1 and gets clipped.
- **Font size shrunk (title 17.2pt → 14.7pt).** `_insert_full_text` calls `insert_textbox(rect, ..., fontsize=size, lineheight=block.line_height)`. For 2 lines PyMuPDF requires `2 * size * line_height` (≈39.9pt) while the real bbox height for 2 lines is `size + size * line_height` (≈37.1pt). So even a faithful 2-line translation shrinks the title. Try `start_size` with a line-height-aware vertical tolerance before shrinking; only fall back to shrinking when it truly overflows; keep min 6pt and the clipping counter/marker.

Desired split rules in `paper.py` for same-baseline segments (horizontal `line` entries in one PyMuPDF block):
- small horizontal gap (≤ ~2× font size): merge into one visual line with a single space, e.g. `2` + `Related Works` → `2 Related Works`; `4.1` + `Classification on …` → `4.1 Classification on …`;
- large horizontal gap (table cells, figure labels): emit each segment as its own `TextBlock` with its own `bbox`/`redact_bboxes`, so table cells are translated in place in their own columns and never flattened.
Do not change `TranslationEngine`, `CoreFacade`, cache identity, or classifier logic (card 06 owns `classify.py`).

Relevant files: `sidecar/wavreader_sidecar/paper.py`, `sidecar/wavreader_sidecar/rebuild.py`, tests under `sidecar/tests/` (`test_paper*`, `test_rebuild*` or new `test_layout_fidelity.py`).

## Deliverable

- `paper.py`: group lines that share a baseline (vertical overlap / origin-y tolerance) into visual lines; within a visual line, join adjacent segments separated by a small gap into one text line with a space, and split segments separated by a large gap into separate `TextBlock`s carrying their own bbox/redaction boxes and style. Keep existing drop-cap, marker/decoration, alignment, indentation behaviour working.
- `rebuild.py`: in `_insert_full_text`, attempt the original `block.font_size` first using a rect extended vertically by roughly `start_size * max(0.0, line_height - 1.0) + 0.5` (fit tolerance only; text draws at the original position); then shrink 0.5pt steps as before if it still overflows; keep `min_font_size` floor, clipping marker and counter unchanged.
- Unit tests covering: heading same-baseline merge (`2` + `Related Works` → one block text `2 Related Works`, one line); table header/row same-baseline cells split into separate per-cell blocks with original x-ranges; two-line 17.2pt title fits at 17.2pt without shrinking (no marker), and overlong text still shrinks/clips with the marker.
- Run `scripts/check.ps1` (worktree: create `sidecar/.venv` and empty `src-tauri/sidecar-dist` first if missing — both ignored, never commit). Commit on your worktree branch; do not merge/push; do not edit `.scratch/`.

## Acceptance

- [x] Same-baseline segments with small horizontal gap merge into one visual line with a space (section headings no longer contain `\n` and fit on one line).
- [x] Same-baseline segments with large horizontal gap become separate per-cell `TextBlock`s with their own bboxes; table rows/columns are no longer flattened into one block.
- [x] `_insert_full_text` keeps the original `block.font_size` when the translation fits with line-height tolerance (GAM title stays 17.2pt); shrinking/min 6pt/clipping marker still work as fallback.
- [x] New unit tests cover heading merge, table-cell split, and title font-size preservation; `scripts/check.ps1` passes.

## Comments

- Worker 实现 commit `e24ce15`，两轴 review 均 OK with notes；合入 `2023b63`。
- 冒烟发现表头 `Parameters / FLOPs / Top-1 Error (%) / Top-5 Error (%)`（间隙 1.2–1.27×字号）被默认 2.0 阈值合并，修复 worker commit `dd452b8`：默认阈值收紧为 0.8，章节编号（`\d+(\.\d+)*` / 附录字母）+ `≤1.5×字号` 仍合并；补回归测试；合入 `cb032b4`。
- 真实 GAM 冒烟验证：标题 17.2pt 保持；`2 Related Works` 等 4 个章节标题正常译为 `2 相关工作` 等；表头与数据单元格各自成块、列对齐、数字未被动；图内标签保留。
- 待改进（不阻塞）：纯数字左段在 ≤1.5×字号时可能被当章节编号合并；旋转块容差与 `.ttc` 字体加载建议后续覆盖。
