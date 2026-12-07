# Tauri Rust shell with a lazy Python sidecar

WaveReader ships as a Tauri (Rust) desktop app whose UI renders through Edge WebView2 and `pdf.js`. The startup path is native Rust plus the webview, so launch is near-instant. All heavy PDF work (PyMuPDF extraction and in-place rebuild) and the Translation Engine client live in a Python sidecar that launches lazily on the first Paper open (to extract Text Blocks and report translatability) and stays warm for the session, keeping the proven PyMuPDF pipeline without paying the Python startup cost on app launch.

## Considered Options

- **pywebview + Python core** (previously chosen, dropped): simple single language, but its ~0.8–1.5s cold start is dominated by Python interpreter + PyMuPDF import. Tauri keeps launch native and defers the Python cost to the on-demand translate step.
- **Pure Rust PDF pipeline** (rejected): one binary and fastest startup, but in-place bounded-box text replacement with CJK font embedding and auto-fit is far more work and risk in Rust; the `pdfium`/`mupdf` bindings don't expose PyMuPDF's editing ergonomics.
- **Electron + Python sidecar** (rejected): heavier memory and bundle than Tauri for no gain.

## Consequences

- Two runtimes and an IPC boundary: the Rust shell talks to the Python sidecar over JSON-RPC (stdio or localhost). The sidecar is packaged with PyInstaller **onedir** (never `--onefile`) and shipped as a Tauri sidecar resource; the Rust side owns its lifecycle (lazy start, warm for the session, stop on exit).
- The first Paper open pays a one-time sidecar startup (~1s); later opens, viewing, scrolling, and comparison reuse the warm sidecar and stay native-fast.
- The app depends on Edge WebView2 being present on Windows clients (ships with modern Windows / can be bootstrapped).
