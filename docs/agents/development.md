# 开发环境与检查

## 前置

- Node.js + pnpm
- Rust（`cargo`）
- Python 3.9
- Windows 10/11（本项目当前按 Windows 打包）

## 首次安装

```powershell
pnpm install
python -m venv sidecar/.venv
sidecar/.venv/Scripts/pip install -r sidecar/requirements.txt -r sidecar/requirements-dev.txt
git config core.hooksPath .githooks
```

最后一条启用仓库的 pre-commit 钩子；之后每次提交都会运行 `scripts/check.ps1`。

## 检查

```powershell
scripts/check.ps1
```

依次运行：`tsc --noEmit`、vitest、`cargo fmt --check`、`cargo test`、sidecar pytest。提交前必须通过。没有 CI；这个脚本和 pre-commit 钩子是当前的自动护栏。

## 开发与打包

```powershell
pnpm tauri dev
sidecar/build.ps1        # 校验/下载离线模型并构建 PyInstaller sidecar
pnpm tauri build
```

- 若仓库存在本地 `.cargo/config.toml`，Rust 产物可能在 `C:\cargo-target\WaveReader`，而不是 `src-tauri/target`。debug 可执行文件是 `<cargo-target>/debug/wavreader.exe`。
- 离线模型归档在 `src-tauri/argos-models/translate-en_zh-1_9.argosmodel`，不进 Git；`sidecar/build.ps1` 会调用 `fetch-argos-model.ps1` 校验 SHA-256。
- 真实模型单测需设置 `WAVREADER_ARGOS_MODEL_DIR` 指向解压后的模型目录，否则跳过。

## Argos 冒烟

```powershell
sidecar/build.ps1
scripts/smoke-argos.ps1
```

脚本直接启动 packaged sidecar，覆盖：模型解压、`test_connection`、真实翻译、中文文本、缓存命中 `argos-en-zh@1.9`、模型准备进度。GUI 只用于最终视觉检查。

## 缓存与配置

- 配置：`%APPDATA%\com.wavreader.app\settings.json`
- 译文缓存：`%LOCALAPPDATA%\com.wavreader.app\translations\<paper_id>\<engine>\<target>\`
- 离线模型：`%APPDATA%\com.wavreader.app\argos\en_zh\1.9\`

## Windows GUI 冒烟注意

- 原生文件对话框要用 windows-mcp `Snapshot` 的 UI tree 定位；重复打开对话框会让应用停在“正在打开…”。重试前先确认旧对话框已关闭。
- 全屏 Screenshot 有缩放，图片坐标需乘以缩放系数；region Screenshot 一般与虚拟桌面坐标一致。优先用 region 截图减少 token。
