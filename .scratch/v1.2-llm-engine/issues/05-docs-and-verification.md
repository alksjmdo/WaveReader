# 05: Docs, README, and end-to-end verification

**What to build:** Finish the documentation touches for the LLM engine and verify the full check and a manual smoke run.

**Blocked by:** 03, 04

**Status:** ready-for-agent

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

- [ ] README documents the LLM engine and its settings.
- [ ] `scripts/check.ps1` passes.
- [ ] Manual smoke completes: generate, compare, export, reopen-cache-hit, model-change-rebuild.
- [ ] A paper with repeated terms shows the same translation for ledger terms across blocks.

## Comments

- Router 注：自动化部分（README + `scripts/check.ps1`）由 Worker 完成；带真实 OpenAI 兼容端点/Ollama 的手动冒烟（生成→对比→导出→重开命中→换模型重建）需要真实端点，若环境无端点，请在报告里写清待人工完成，不要假装已完成或用假端点代替。
