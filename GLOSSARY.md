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
An external service that turns Text Blocks into Target Language text (DeepL first; an LLM option later).
_Avoid_: Translator, model

**Target Language**:
The language Text Blocks are translated into.

**Compare View**:
The side-by-side view pairing Original and Translated Paper page-aligned, with optional synchronized scrolling.
_Avoid_: Diff view
