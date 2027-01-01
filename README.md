# WaveReader

本地桌面论文阅读器：在一个应用窗口内以多个 Paper Tab 打开文本型 PDF，翻译并生成保留排版的译文 PDF，支持原文 / 译文 / 对比阅读与导出。

## 功能

- 顶部 Tab Bar 管理多个 Paper Tab：窗口顶部（工具栏上方）的 Tab Bar 列出已打开的 Paper Tab（文件名、关闭 ×、活动状态与“生成中…”指示，悬停显示完整路径），Paper Tab 较多时可横向滚动；末尾的“+”与工具栏的“打开 PDF”都会打开多选文件对话框
- 多种打开方式：工具栏“打开 PDF”与 Tab Bar 的“+”可一次选择多个 PDF；可一次拖放多个 PDF 文件；点击“最近打开”条目会打开或激活对应 Paper Tab。同一路径（Windows 下不区分大小写）已打开时只会激活已有 Paper Tab，不会重复加载；多文件拖放中的无效或不可读文件会被跳过并在全局提示中汇总，有效 PDF 照常打开，若全部失败则现有 Paper Tab 保持不变
- 每个 Paper Tab 独立保留阅读状态：视图模式（原文 / 译文 / 对比）、当前页、缩放、原文与译文窗格的滚动位置、已加载的译文与缓存命中状态、加载与生成状态、提示与错误；切换 Paper Tab 时完整恢复，设置（翻译引擎、目标语言、对比视图同步滚动）与最近打开列表为全局共享
- 关闭与快捷键：点击 Paper Tab 上的 × 或按 `Ctrl+W` 关闭当前 Paper Tab，并优先激活其右侧相邻 Paper Tab，否则激活左侧相邻 Paper Tab；关闭最后一个 Paper Tab 后回到空状态（欢迎页与最近打开）。关闭会释放该 Paper Tab 已加载的 PDF 并忽略其迟到的异步结果，不弹未保存确认；正在生成译文的 Paper Tab 暂不可关闭（关闭按钮禁用，`Ctrl+W` 被忽略），生成完成后才可关闭
- 翻页与缩放
- 自动判断文本型 / 扫描件，并检测源语言
- 三种翻译引擎：
  - **DeepL**（默认，需要 API 密钥，密钥保存在 Windows 凭据库）
  - **Argos（离线）**：随安装包附带英中模型，无需账号与网络；仅支持英文原文 → 简体中文
  - **LLM**：任意 OpenAI 兼容端点，填写 Base URL 与模型名称，API 密钥可选（本地服务可留空）
- 原地重建译文：页数与图片位置保持不变；公式、代码、引用编号不翻译
- 本地缓存与增量重试；对比视图；导出译文

## 多 Paper Tab

- **全局单生成 / 单导出**：同一时间只运行一个译文生成或导出任务。某个 Paper Tab 生成期间可自由切换 Paper Tab、翻页、缩放并使用对比视图，进度与完成 / 失败提示仍留在发起生成的 Paper Tab 上（即使当前不活跃）；其他 Paper Tab 的“生成译文”按钮禁用并提示“另一标签正在生成译文”，导出同样全局串行并对应当前 Paper Tab（“另一标签正在导出译文”）。
- **限制**：重启后不恢复已打开的 Paper Tab（启动回到空状态），“最近打开”列表仍最多 10 条且是唯一持久化列表；不设 Paper Tab 数量上限，也不自动卸载未激活的 Paper Tab，内存随打开的 Paper Tab 增长，关闭后释放；不支持 Paper Tab 拖拽排序、右键菜单、固定 / 复制 Paper Tab、多窗口或同屏并排显示多个 Paper。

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
