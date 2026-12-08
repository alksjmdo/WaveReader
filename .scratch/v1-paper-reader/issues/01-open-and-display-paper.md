# 01: Open and display a Paper

**What to build:** The user launches the desktop app, opens a text-based PDF **Paper**, and reads it. Covers file dialog and drag-and-drop opening, recent files, page navigation, zoom, and a clear error for unreadable files.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] App launches as a desktop window and shows an empty state prompting to open a **Paper**
- [x] A **Paper** opens via file dialog and via drag-and-drop
- [x] The **Paper** renders faithfully (text, figures, multi-column layout) through `pdf.js`
- [x] The user can navigate pages (next/prev, jump) and zoom
- [x] Recently opened **Papers** are listed and reopenable
- [x] An unreadable or invalid file shows a clear error
- [x] Manual smoke: open a sample paper and read it
