# WaveReader

A local desktop paper reader for personal and small friend-group use. It opens text-based PDF papers, generates a layout-preserving Translated Paper via an external Translation Engine, and shows the two side by side for comparison.

## Language

**Paper**:
A text-based PDF the reader opens; the source artifact the app works on.
_Avoid_: Document, file

**Original**:
A Paper exactly as provided, shown unmodified in Compare View.
_Avoid_: Source

**Text Block**:
A contiguous region of text on a page of a Paper (a paragraph or a column fragment) that is translated as one unit and replaced in place.
_Avoid_: Segment, chunk

**Translated Paper**:
A generated PDF that keeps a Paper's layout and images while replacing each Text Block's text with its translation.
_Avoid_: Translation file, output PDF

**Translation Engine**:
A component that turns Text Blocks into Target Language text. Ships DeepL (cloud service), Argos (local, offline model), and LLM (any OpenAI-compatible endpoint).
_Avoid_: Translator, model (for the engine itself)

**Terminology Ledger**:
The fixed set of one term → one translation decisions extracted from a Paper before its Text Blocks are translated, so the same concept reads the same in every Text Block.
_Avoid_: glossary (that is this project's word list), term list

**Offline Model**:
A translation model bundled with the app and run locally by a Translation Engine with no network access. v1 bundles the Argos English→简体中文 model.
_Avoid_: local service, model package

**Target Language**:
The language Text Blocks are translated into.
_Avoid_: Output language

**Compare View**:
The side-by-side view pairing Original and Translated Paper page-aligned, with optional synchronized scrolling.
_Avoid_: Diff view

**Paper Tab**:
One open Paper in the single application window, with its own view state (view mode, current page, zoom, scroll position, loaded Original / Translated Paper, notices). Switching Paper Tabs swaps which Paper is shown in the reader; inactive Paper Tabs stay loaded in memory.
_Avoid_: Document, window, session

**Tab Bar**:
The strip above the toolbar listing the open Paper Tabs with their generating state, a close control per Paper Tab, and a “+” button that opens a Paper. Shown whenever at least one Paper Tab is open.
_Avoid_: tab strip
