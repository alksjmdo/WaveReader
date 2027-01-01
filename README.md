# WaveReader

本地桌面论文阅读器：打开文本型 PDF，翻译并生成保留排版的译文 PDF，支持原文 / 译文 / 对比阅读与导出。

## 功能

- 打开、拖放、最近打开 PDF；翻页与缩放
- 自动判断文本型 / 扫描件，并检测源语言
- 三种翻译引擎：
  - **DeepL**（默认，需要 API 密钥，密钥保存在 Windows 凭据库）
  - **Argos（离线）**：随安装包附带英中模型，无需账号与网络；仅支持英文原文 → 简体中文
  - **LLM**：任意 OpenAI 兼容端点，填写 Base URL 与模型名称，API 密钥可选（本地服务可留空）
- 原地重建译文：页数与图片位置保持不变；公式、代码、引用编号不翻译
- 本地缓存与增量重试；对比视图；导出译文

## LLM 引擎

在设置中把翻译引擎选为 **LLM** 后配置：

- **LLM Base URL**（必填）：OpenAI 兼容端点，例如 `https://api.openai.com/v1`；本地 Ollama / LM Studio 填其 OpenAI 兼容地址。应用只调用 `POST {Base URL}/chat/completions`。
- **LLM 模型名称**（必填）：例如 `gpt-4o-mini`。
- **LLM API 密钥**（可选）：保存在 Windows 凭据库（服务 `WaveReader`，账户 `LLM API key`）；本地服务可留空，留空时请求不发送 `Authorization` 头。已保存密钥后，输入框留空并保存会保持不变；点「清除密钥」才会删除。
- **目标语言**：支持全部 9 种目标语言（不像 Argos 仅限简体中文）。
- **测试连接**：向端点发送一次最小对话请求，可用尚未保存的 Base URL、模型名称和密钥测试，并返回连接成功或中文分类错误。

设置保存在 `settings.json` 的 `llm_base_url`、`llm_model`（密钥不写入 `settings.json`）。生成前会先为每篇论文提取一份**术语账本**（术语 → 固定译法），缓存到 `<译文缓存目录>/<paper_id>/glossary/llm@<slug>@v1/<目标语言>.json`，可手工编辑；少于 5 个可翻译文本块时跳过提取，提取失败不会阻塞生成。每个文本块请求都会附带术语账本以及前后相邻文本块原文（各截断至 200 字符）作为上下文，让同一术语在不同文本块中保持同一译法。

缓存标识为 `llm@<slug>@v1`，其中 `<slug>` 由模型名称转换而来（小写，`a-z0-9._-` 之外的字符归一为 `-`）。Base URL 与术语账本不参与缓存标识：更换模型会按新标识重建译文，修改术语账本不会让已有文本块失效；提示词规则有大改时提升 `PROMPT_VERSION`。单请求超时 60 秒，429/5xx/网络错误最多重试 2 次（指数退避，遵守 `Retry-After`），400/401/403/404 不重试。

## 开发

需要 Node.js、pnpm、Rust、Python 3.9。

```powershell
pnpm install
python -m venv sidecar/.venv
sidecar/.venv/Scripts/pip install -r sidecar/requirements.txt -r sidecar/requirements-dev.txt
pnpm tauri dev
```

打包：

```powershell
sidecar/build.ps1          # 下载/校验离线模型并构建 Python sidecar
pnpm tauri build
```

## 第三方许可

- 离线翻译使用 [Argos Translate](https://github.com/argosopentech/argos-translate) 的英中模型（由 OPUS 语料训练）。模型以 [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可分发。
- DeepL 译文由 [DeepL SE](https://www.deepl.com/) 提供，使用需遵守其服务条款。
- PDF 解析与渲染使用 [PyMuPDF](https://pymupdf.readthedocs.io/)（AGPL）与 [pdf.js](https://mozilla.github.io/pdf.js/)（Apache-2.0）。
