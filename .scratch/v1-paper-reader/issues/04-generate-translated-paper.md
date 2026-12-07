# 04: Generate a layout-preserving Translated Paper (cache, overflow, retry)

**What to build:** Clicking "生成译文" turns a **Paper** into a **Translated Paper**. Extract every **Text Block**, translate with bounded concurrency, and rebuild each page in place so page count and image positions are preserved. Translate figure/table captions; leave formulas, code, and citation numbers untranslated. Auto-fit text, with a subtle clip marker when it can't fit at the minimum font size. Cache locally, invalidate on engine/language change, allow retrying only unfinished blocks, and show progress.

**Blocked by:** 02, 03

**Status:** ready-for-agent

- [ ] "生成译文" produces a **Translated Paper** with identical page count and image positions to the **Original**
- [ ] Each **Text Block** is replaced in its original bounding box with its translation
- [ ] Formulas, code, and citation numbers remain untranslated; figure and table captions are translated
- [ ] Translated text auto-fits; when it doesn't fit at the minimum font size it is clipped and marked
- [ ] Generation shows progress while it runs
- [ ] Results are cached; reopening reuses the cache; changing engine or **Target Language** invalidates it
- [ ] A partial failure can be retried without re-requesting completed blocks
- [ ] Core behavior is tested through `generate_translation` with a stub engine and fixture PDFs: page count, image positions, block replacement, untouched formulas, cache hit avoids duplicate engine calls, retry only requests unfinished blocks
