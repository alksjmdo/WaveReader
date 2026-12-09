# WaveReader

## 语言

所有回答、说明和面向用户的文字一律使用中文。

## 开发

安装、检查、打包、离线模型和 GUI 冒烟见 `docs/agents/development.md`。提交前运行 `scripts/check.ps1`；钩子用 `git config core.hooksPath .githooks` 启用。

## Agent skills

### Implementation

`/implement` 时，工单的验收标准视为已确认的测试接缝：先列出接缝并继续，不要为此阻塞提问。

### Issue tracker

Issues, specs, and tickets live as markdown under `.scratch/` (local tracker). See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical roles mapped to default strings. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` + `docs/adr/`. See `docs/agents/domain.md`.
