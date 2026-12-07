# Translated Paper preserves original layout in place

The Translated Paper must keep each Paper's layout and images so Compare View can align Original and Translated Paper page for page. We therefore generate it by replacing every Text Block in its original bounding box with translated text (auto-fitting font, allowing small box adjustments) rather than reflowing the document, and we leave formulas, code, and citation numbers untranslated while translating figure and table captions.

## Considered Options

- **Bilingual reflow** (rejected): simple to build but discards the original layout, so page-aligned comparison is lost.
- **Pure-translation reflow** (rejected): same alignment loss, and drops the original for comparison.

## Consequences

- Page count and image positions stay identical, which makes page-level synchronized scrolling reliable.
- Risk of overflow/underflow and font substitution on tight or unusual layouts; we accept clipping with a subtle marker as the fallback.
