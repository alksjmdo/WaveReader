# WaveReader

本地桌面论文阅读器：打开文本型 PDF，翻译并生成保留排版的译文 PDF，支持原文 / 译文 / 对比阅读与导出。

## 功能

- 打开、拖放、最近打开 PDF；翻页与缩放
- 自动判断文本型 / 扫描件，并检测源语言
- 两种翻译引擎：
  - **DeepL**（默认，需要 API 密钥，密钥保存在 Windows 凭据库）
  - **Argos（离线）**：随安装包附带英中模型，无需账号与网络；仅支持英文原文 → 简体中文
- 原地重建译文：页数与图片位置保持不变；公式、代码、引用编号不翻译
- 本地缓存与增量重试；对比视图；导出译文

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
