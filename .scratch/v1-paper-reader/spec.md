Status: ready-for-agent

# WaveReader v1 — Local bilingual paper reader

## Problem Statement

The user (and a small circle of friends) reads academic **Papers** that are written in English, which is a barrier to reading. Existing PDF readers either don't translate at all, or translate in a way that scrambles the layout and figures so the reader can no longer line the translation up against the original. They want a simple, local desktop tool: open a **Paper**, get a **Translated Paper** that still looks like the original (same layout, same images, same page count), and read the **Original** and the **Translated Paper** side by side.

## Solution

A local desktop app. The user opens a text-based PDF (**Paper**) and sees it rendered. They click "生成译文"; the app extracts every **Text Block**, sends it to a **Translation Engine** (DeepL, using the user's own key) in the **Target Language** (default 简体中文), and rebuilds a **Translated Paper** that keeps each page's layout and images while replacing each **Text Block**'s text in place. The **Translated Paper** is cached locally and can be exported. **Compare View** then shows the **Original** and **Translated Paper** side by side with continuous, optionally page-synchronized scrolling. Everything is local: no accounts, no cloud.

## User Stories

1. As a reader, I want to open a **Paper** from a file dialog, so that I can start reading a PDF I already have.
2. As a reader, I want to drag and drop a PDF onto the window, so that opening is fast.
3. As a reader, I want to reopen a recently opened **Paper**, so that I don't hunt for the file again.
4. As a reader, I want the **Paper** rendered faithfully (text, figures, multi-column layout), so that it looks like the PDF I expect.
5. As a reader, I want to zoom and navigate pages (next/prev, jump to page), so that I can read comfortably.
6. As a reader, I want a clear message when a PDF has no extractable text (a scanned PDF), so that I understand why translation isn't offered.
7. As a reader, I want to explicitly click "生成译文" rather than have it run on open, so that I control when my key and network are used.
8. As a reader, I want to see progress while a **Translated Paper** is being generated, so that I know it's working.
9. As a reader, I want translation to run with limited concurrency, so that it finishes reasonably fast without hammering the service.
10. As a reader, I want a **Translated Paper** that has the same page count and image positions as the **Original**, so that I can compare page by page.
11. As a reader, I want each **Text Block** replaced by its translation in the original position, so that the reading flow is preserved.
12. As a reader, I want translated text auto-fitted to its box, so that it isn't truncated where possible.
13. As a reader, I want a subtle marker when a translation is clipped because it can't fit even at the minimum font size, so that I know content was cut rather than silently lost.
14. As a reader, I want formulas, code, and citation numbers left untranslated, so that technical content stays correct.
15. As a reader, I want figure and table captions translated, so that I understand what they show.
16. As a reader, I want the **Translated Paper** cached locally, so that reopening it is instant and doesn't re-spend translation quota.
17. As a reader, I want to export ("另存为") the **Translated Paper** to a location I choose, so that I can keep or share the file.
18. As a reader, I want the cache to invalidate when I change the **Translation Engine** or **Target Language**, so that I'm not shown stale translations.
19. As a reader, I want the **Compare View** to show the **Original** and **Translated Paper** side by side, so that I can read both at once.
20. As a reader, I want continuous scrolling in each pane, so that reading long papers is smooth.
21. As a reader, I want synchronized scrolling that keeps the same page index aligned, so that the two panes track together.
22. As a reader, I want to turn synchronization on or off in settings, so that I can decouple the panes when I want to compare non-adjacent pages.
23. As a reader, I want a page jump control in **Compare View**, so that I can move both panes quickly.
24. As a user, I want to enter my own DeepL key in settings, so that translation uses my account and cost.
25. As a user, I want my key stored only locally and encrypted, so that it isn't exposed.
26. As a user, I want to pick the **Target Language**, defaulting to 简体中文, so that I read in my preferred language.
27. As a user, I want the source language auto-detected, so that I don't have to set it per paper.
28. As a user, I want a settings page with exactly the needed options, so that the app stays simple.
29. As a user, I want a clear error and recovery path when the key is missing, invalid, or the network fails, so that I can fix it without losing work.
30. As a user, I want the app to launch near-instantly, so that opening it is frictionless.
31. As a user, I want a translation that failed partway to be retryable without redoing completed blocks, so that I don't waste time or quota.
32. As a user, I want all data (Paper, Translated Paper, key) to stay on my machine, so that my reading stays private.
33. As a user, I want a choice for how overflowing translations are handled (minimum font size vs. clipping), so that I can tune the trade-off.

## Implementation Decisions

- **Shell**: Tauri (Rust) desktop app; UI rendered through Edge WebView2 with `pdf.js` for both the **Original** and the **Translated Paper**. Rust owns the window, settings persistence, and sidecar lifecycle.
- **Python sidecar**: a separate Python process using PyMuPDF for extraction and in-place rebuild plus the Translation Engine client, launched lazily on the first **Paper** open (to extract **Text Blocks** and report translatability), kept warm for the session, and stopped on exit; it never starts during app launch. Communication is JSON-RPC over stdio or a local port. Packaged with PyInstaller **onedir** and shipped as a Tauri sidecar resource.
- **Core facade (the seam)**: the Python side exposes a single facade the shell calls:
  - `open_paper(path) -> PaperInfo` — page count, whether text is extractable, detected source language, per-page **Text Block** count.
  - `generate_translation(paper, options) -> TranslationResult` — produces the **Translated Paper** and reports progress, failures, and cache hits.
  - `export_translation(paper, destination)` — writes the cached **Translated Paper** to a chosen path.
  - Cache status queries for the UI.
- **Translation Engine adapter**: an interface with a DeepL implementation in v1 and a reserved LLM implementation selected in settings later. Tests inject a stub adapter.
- **Text Block extraction**: use PyMuPDF to get text blocks with page index and bounding boxes; treat each block as one translation unit.
- **In-place rebuild**: for each **Text Block**, place the translated text inside the original bounding box, auto-fitting the font size; allow small box adjustments; when it still doesn't fit at the minimum font size, clip and add a subtle marker. Leave formulas, code, and citation numbers untranslated; translate figure and table captions.
- **Caching**: key each translated **Text Block** by a hash of its source text plus engine + target language + relevant options; store the assembled **Translated Paper** in the app data directory; invalidate on engine or language change; support partial-progress retry.
- **Concurrency**: translate with a bounded worker pool to balance speed and service limits.
- **Settings** (exactly five): Translation Engine (DeepL; LLM placeholder), DeepL key (encrypted at rest via the OS credential store), Target Language, synchronized scrolling on/off, overflow handling (minimum font size vs. clipping).
- **Compare View**: two continuous-scroll panes; optional scroll synchronization aligned by page index; a shared page-jump control.
- **Data**: local only; no accounts, no cloud, no telemetry.
- **Startup performance**: native Rust launch path; the Python sidecar and its heavy imports load lazily on the first **Paper** open (extraction) or first translation, never during app launch.

## Testing Decisions

- A good test exercises **external behavior** through the Python core facade, not implementation details. It injects a **stub Translation Engine** and uses small fixture PDFs.
- Tests assert observable outcomes: page count preserved, image positions preserved, each **Text Block** text replaced by the stub's output, formulas/code/citation numbers untouched, cache hits avoid duplicate engine calls, and partial-failure retry only re-requests unfinished blocks.
- Modules tested: **Paper** extraction (`open_paper`), **Translated Paper** rebuild (`generate_translation`), and the translation cache/orchestration.
- Prior art: none yet (greenfield). Establish a pytest suite with fixture PDFs and a fake engine adapter as the project's baseline.
- The Rust shell and the `pdf.js` UI are not unit-tested in v1; they are covered by manual smoke checks (open, translate, compare, sync toggle, export).

## Out of Scope

- Scanned PDFs / OCR.
- Non-PDF inputs (LaTeX source, arXiv HTML).
- Accounts, cloud sync, sharing, or multi-user collaboration.
- The LLM translation engine itself (v1 only reserves a placeholder in settings; DeepL is the implemented engine).
- Paragraph-level or sentence-level highlighting/linking beyond page-index scroll synchronization.
- Mobile or hosted web versions.

## Further Notes

- Domain vocabulary is defined in `GLOSSARY.md` (Paper, Original, Text Block, Translated Paper, Translation Engine, Target Language, Compare View).
- ADR-0001 records the layout-preserving in-place rebuild decision; ADR-0002 records the Tauri shell plus lazy Python sidecar decision.
- Measured on the dev machine: bare Python start ~150ms, `import fitz` ~750ms; the lazy-sidecar design keeps these off the launch path.
