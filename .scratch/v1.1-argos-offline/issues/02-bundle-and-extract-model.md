# 02: Bundle the Argos model and extract it on first use

**What to build:** Ship `translate-en_zh-1_9.argosmodel` inside the installer and extract it into the app data directory the first time Argos is used, fully offline.

**Blocked by:** 01

**Status:** ready-for-agent

## Context

- Download URL: `https://argos-net.com/v1/translate-en_zh-1_9.argosmodel` (67.5 MB). Verify SHA-256 `433E7C4F034D87FBE2353161E05F18646D7999452F801A4E1F0378522B9850AB`.
- The sidecar is shipped as a Tauri resource today (`src-tauri/sidecar-dist/`, resolved via `BaseDirectory::Resource`); follow the same pattern for `argos-models/`.
- App data target: `<app_data>/argos/en_zh/1.9/` (sidecar reads `model/`, `sentencepiece.model`, `metadata.json` from there).
- Extraction must be atomic/idempotent: no partial directory on failure; a second call is a no-op.

## Deliverable

- `sidecar/fetch-argos-model.ps1`: download to `src-tauri/argos-models/translate-en_zh-1_9.argosmodel` only if missing, verify the SHA-256, fail loudly otherwise. `sidecar/build.ps1` invokes it. Gitignore `src-tauri/argos-models/`.
- `tauri.conf.json` bundles `argos-models/`; Rust resolves the archive via `BaseDirectory::Resource` (dev + installed layouts).
- Sidecar RPC `ensure_argos_model(archive, model_dir)`:
  - extract the zip to `model_dir` atomically (temp dir + rename), verifying `metadata.json` (`package_version`, `from_code`, `to_code`);
  - return model version/path; emit progress notifications (`准备离线模型…`) so the UI can show it;
  - clear Chinese errors for missing archive, corrupt zip, or version mismatch.
- Python tests build a tiny fixture zip (metadata + dummy files) and cover: fresh extract, repeat call, corrupt archive, wrong version.
- Confirm `pnpm tauri build` places the archive under the installed resource dir and increases the installer by roughly the model size.

## Acceptance

- [ ] `sidecar/build.ps1` produces a sidecar build that includes the verified model in the installer.
- [ ] First `ensure_argos_model` extracts offline into app data and reports version `1.9`.
- [ ] Calling it again does not re-extract or leave temp directories.
- [ ] Corrupt archive / version mismatch / missing archive produce clear Chinese errors.
- [ ] Installed-layout smoke: archive resolves from the app resources with no repo paths.
