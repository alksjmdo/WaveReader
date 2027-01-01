# 05: Docs, README, and end-to-end verification

**What to build:** Finish the documentation touches for the LLM engine and verify the full check and a manual smoke run.

**Blocked by:** 03, 04

**Status:** resolved

## Context

- `GLOSSARY.md` and `docs/adr/0004-llm-openai-compatible-engine.md` are already written from the grilling session.
- `README.md` currently lists DeepL and Argos only (and Argos model attribution); add a short LLM engine section (OpenAI-compatible endpoint, Base URL + model + optional key, terminology ledger and neighbour context, cache identity `llm@<slug>@v1`); no third-party attribution needed.
- `docs/agents/development.md` covers install/check/build; `scripts/check.ps1` is the pre-commit gate.

## Deliverable

- README LLM section.
- Update `.scratch/v1.1-argos-offline/spec.md` "Out of scope — An LLM engine" is left as historical; do not edit old specs. `docs/adr/0003` stays as the Argos decision (LLM was deferred then, now delivered by 0004).
- Run `scripts/check.ps1` and fix any failures.
- Manual smoke: with a real OpenAI-compatible endpoint (or local Ollama), set LLM, test connection, generate a two-page English paper with repeated terminology, compare, export, reopen (cache hit), then change the model and confirm a fresh cache identity.

## Acceptance

- [x] README documents the LLM engine and its settings.
- [x] `scripts/check.ps1` passes.
- [x] Manual smoke completes: generate, compare, export, reopen-cache-hit, model-change-rebuild.
- [x] A paper with repeated terms shows the same translation for ledger terms across blocks.

## Comments

- Worker 完成 README 补充（commit `11468bb`），`scripts/check.ps1` 全通过；两轴 review OK with notes（P2：README 未说明账本提取单独重试、4xx 规则仅限译文请求；slug 规则可补全；账本 JSON 骨架可补；`glossary` 目录名与 GLOSSARY 避用词）。
- 真实端点冒烟（Router 代跑，headless sidecar，DeepSeek）：`GAM_Attention.pdf`（6 页英文）用 LLM（base `https://api.deepseek.com`、model `deepseek-flash`）生成成功：76/76 块、41.3s、ledger 40 词、72 条缓存；重开 `translation_status` 命中缓存；导出 6 页 PDF 正常；换 `deepseek-v4-pro` 缓存身份为 `llm@deepseek-v4-pro@v1` 且未命中（未跑整套重建）。术语一致性抽查：Global Attention Mechanism 3/3、channel attention 9/9、spatial attention 9/9 命中账本译法。
- 待人工：GUI 对比视图目检后勾「Manual smoke」框，再把本卡置 resolved。
- 用户体验反馈（GUI 目检 GAM_Attention.pdf 译文）：部分标题未译/被截断（`2 Related Works` 等渲染为 `2…`+橙点）；字号未保持（标题 17.2pt→14.7pt）；表格内容错位/裁切（整表段落被压进第一列并出现橙点）；含数学符号的长段落被整段跳过；图中微小标签被改写。拆成修复卡 06（分类器）与 07（几何/字号），冒烟验收等两卡合入后重跑再勾。
- 修复后重跑（06/07/08 均已合入，缓存全命中 2.1s）：86 个可译块全部完成、`clipped_blocks=0`、6 页无橙色裁切点；章节标题已译，标题 17.2pt 保持；四张表列对齐、数字与模型行保留、表头译出；图内小标签未动；3 段含数学符号正文已译。剩余小问题（不阻塞）：LLM 把 `4 × 10−4` 译成 `4 × 10−5`（指数变化，prompt 需加强但未 bump PROMPT_VERSION）；SimSun 缺 `⊗`/`−` 等数学字形时符号不显示；参考文献部分英中混排。GUI 对比视图待用户重启 app 后确认。
- 用户已确认 GUI 目检通过。换模型整套重建已完成：`deepseek-v4-pro` 86/86 块、185.8s、`clipped_blocks=0`、新缓存目录 `llm@deepseek-v4-pro@v1`；应用设置仍用 `deepseek-flash`（后续默认继续用 flash）。

## Comments

- Router 注：自动化部分（README + `scripts/check.ps1`）由 Worker 完成；带真实 OpenAI 兼容端点/Ollama 的手动冒烟（生成→对比→导出→重开命中→换模型重建）需要真实端点，若环境无端点，请在报告里写清待人工完成，不要假装已完成或用假端点代替。
