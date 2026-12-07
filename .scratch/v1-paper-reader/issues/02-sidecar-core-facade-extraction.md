# 02: Python sidecar + core facade + Text Block extraction

**What to build:** Stand up the Python sidecar and the single core facade the UI calls over JSON-RPC. `open_paper` reports page count, whether text is extractable, detected source language, and **Text Block** count, and the UI shows whether the open **Paper** is translatable (text-based) or not (scanned). Establish the pytest seam with fixture PDFs and a stub engine adapter.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Rust shell launches the Python sidecar lazily, talks to it over JSON-RPC, and stops it on exit
- [ ] `open_paper` returns page count, text-extractable flag, detected source language, and per-page **Text Block** count
- [ ] The UI shows translatable vs. scanned state for the open **Paper**
- [ ] A pytest suite with fixture PDFs exercises `open_paper` external behavior (via the facade, not internals)
- [ ] Sidecar lifecycle keeps launch native-fast (sidecar not started until needed)
