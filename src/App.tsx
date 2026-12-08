import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { getCurrentWebview } from "@tauri-apps/api/webview";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { loadPdfFromBase64 } from "./lib/pdf";
import { languageName, openPaper, totalTextBlocks, type PaperInfo } from "./lib/paper";
import {
  generateTranslation,
  translationStatus,
  type TranslationProgress,
} from "./lib/translation";
import { getSettings } from "./lib/settings";
import { offsetForPosition, pageAtOffset, type PageSlot } from "./lib/scrollSync";
import { PdfPane } from "./components/PdfPane";
import { SettingsPanel } from "./components/SettingsPanel";
import "./App.css";

const RECENT_KEY = "wavreader.recent";
const MIN_SCALE = 0.5;
const MAX_SCALE = 3;
const SCALE_STEP = 0.15;
const SCROLL_LINE = 8;
const SYNC_GUARD_MS = 50;
const SYNC_JUMP_GUARD_MS = 700;

type View = "original" | "translated" | "compare";
type Pane = "original" | "translated";

function loadRecent(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed)
      ? parsed.filter((item): item is string => typeof item === "string")
      : [];
  } catch {
    return [];
  }
}

function baseName(path: string): string {
  const parts = path.split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

function errorMessage(error: unknown): string {
  if (typeof error === "string") return error;
  if (error instanceof Error) return error.message;
  return String(error);
}

function scrollPaneTo(container: HTMLDivElement, top: number) {
  const previous = container.style.scrollBehavior;
  container.style.scrollBehavior = "auto";
  container.scrollTop = Math.max(0, top);
  container.style.scrollBehavior = previous;
}

export default function App() {
  const [originalDoc, setOriginalDoc] = useState<PDFDocumentProxy | null>(null);
  const [translatedDoc, setTranslatedDoc] = useState<PDFDocumentProxy | null>(null);
  const [translatedPath, setTranslatedPath] = useState<string | null>(null);
  const [view, setView] = useState<View>("original");
  const [filePath, setFilePath] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [scale, setScale] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [recent, setRecent] = useState<string[]>(loadRecent);
  const [dragActive, setDragActive] = useState(false);
  const [paperInfo, setPaperInfo] = useState<PaperInfo | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [progress, setProgress] = useState<TranslationProgress | null>(null);
  const [genError, setGenError] = useState<string | null>(null);
  const [genNotice, setGenNotice] = useState<string | null>(null);
  const [syncScroll, setSyncScroll] = useState(false);

  const originalScrollRef = useRef<HTMLDivElement>(null);
  const translatedScrollRef = useRef<HTMLDivElement>(null);
  const originalPageRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const translatedPageRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const syncLock = useRef(false);
  const originalTaskRef = useRef<ReturnType<typeof loadPdfFromBase64> | null>(null);
  const translatedTaskRef = useRef<ReturnType<typeof loadPdfFromBase64> | null>(null);
  const analysisSeq = useRef(0);

  const originalPageCount = originalDoc?.numPages ?? 0;
  const translatedPageCount = translatedDoc?.numPages ?? 0;
  const singlePane: Pane =
    view === "translated" && translatedDoc ? "translated" : "original";
  const activeDoc = singlePane === "translated" ? translatedDoc : originalDoc;
  const numPages =
    view === "compare"
      ? Math.max(originalPageCount, translatedPageCount)
      : activeDoc?.numPages ?? 0;

  const panes = {
    original: {
      scroll: originalScrollRef,
      refs: originalPageRefs,
      pages: originalPageCount,
    },
    translated: {
      scroll: translatedScrollRef,
      refs: translatedPageRefs,
      pages: translatedPageCount,
    },
  };

  const updateRecent = useCallback((updater: (prev: string[]) => string[]) => {
    setRecent((prev) => {
      const next = updater(prev);
      try {
        localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      } catch {
        /* storage unavailable; keep in-memory only */
      }
      return next;
    });
  }, []);

  const registerOriginalRef = useCallback((pageNumber: number, el: HTMLDivElement | null) => {
    if (el) originalPageRefs.current.set(pageNumber, el);
    else originalPageRefs.current.delete(pageNumber);
  }, []);

  const registerTranslatedRef = useCallback((pageNumber: number, el: HTMLDivElement | null) => {
    if (el) translatedPageRefs.current.set(pageNumber, el);
    else translatedPageRefs.current.delete(pageNumber);
  }, []);

  const scrollAllToTop = useCallback(() => {
    requestAnimationFrame(() => {
      for (const ref of [originalScrollRef, translatedScrollRef]) {
        if (ref.current) ref.current.scrollTop = 0;
      }
    });
  }, []);

  const withSyncLock = (action: () => void, duration = SYNC_GUARD_MS) => {
    syncLock.current = true;
    action();
    window.setTimeout(() => {
      syncLock.current = false;
    }, duration);
  };

  const refreshSyncSetting = useCallback(() => {
    getSettings()
      .then((loaded) => setSyncScroll(loaded.sync_scroll))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshSyncSetting();
  }, [refreshSyncSetting]);

  const loadFromPath = useCallback(
    async (path: string) => {
      const seq = ++analysisSeq.current;
      setLoading(true);
      setError(null);
      setPaperInfo(null);
      setAnalysisError(null);
      setGenError(null);
      setGenNotice(null);
      setProgress(null);
      try {
        const base64 = await invoke<string>("read_pdf", { path });
        const task = loadPdfFromBase64(base64);
        const loaded = await task.promise;
        originalTaskRef.current?.destroy().catch(() => {});
        translatedTaskRef.current?.destroy().catch(() => {});
        originalTaskRef.current = task;
        translatedTaskRef.current = null;
        setOriginalDoc(loaded);
        setTranslatedDoc(null);
        setTranslatedPath(null);
        setView("original");
        setFilePath(path);
        setPage(1);
        updateRecent((prev) => [path, ...prev.filter((item) => item !== path)].slice(0, 10));
        scrollAllToTop();
        openPaper(path)
          .then((info) => {
            if (analysisSeq.current === seq) setPaperInfo(info);
          })
          .catch((e) => {
            if (analysisSeq.current === seq) setAnalysisError(errorMessage(e));
          });
        translationStatus(path)
          .then(async (status) => {
            if (analysisSeq.current !== seq) return;
            if (status.needs_rebuild) {
              setGenNotice("检测到旧版译文，请点击“生成译文”重新排版");
              return;
            }
            if (!status.cached || !status.translated_path) return;
            const translated = await invoke<string>("read_pdf", {
              path: status.translated_path,
            });
            const task = loadPdfFromBase64(translated);
            const loaded = await task.promise;
            if (analysisSeq.current !== seq) {
              task.destroy().catch(() => {});
              return;
            }
            translatedTaskRef.current?.destroy().catch(() => {});
            translatedTaskRef.current = task;
            setTranslatedDoc(loaded);
            setTranslatedPath(status.translated_path);
            setGenNotice("已找到本地译文，可切换到“译文”查看");
          })
          .catch((e) => {
            if (analysisSeq.current === seq) setGenError(errorMessage(e));
          });
      } catch (e) {
        setError(errorMessage(e));
      } finally {
        setLoading(false);
      }
    },
    [updateRecent, scrollAllToTop],
  );

  const openDialog = useCallback(async () => {
    try {
      const path = await invoke<string | null>("pick_pdf");
      if (path) await loadFromPath(path);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [loadFromPath]);

  const removeRecent = useCallback(
    (path: string) => {
      updateRecent((prev) => prev.filter((item) => item !== path));
    },
    [updateRecent],
  );

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let disposed = false;
    getCurrentWebview()
      .onDragDropEvent((event) => {
        const payload = event.payload;
        if (payload.type === "enter" || payload.type === "over") {
          setDragActive(true);
        } else if (payload.type === "leave") {
          setDragActive(false);
        } else if (payload.type === "drop") {
          setDragActive(false);
          const path = payload.paths[0];
          if (path) void loadFromPath(path);
        }
      })
      .then((fn) => {
        if (disposed) fn();
        else unlisten = fn;
      })
      .catch(() => {});
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, [loadFromPath]);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let disposed = false;
    listen<TranslationProgress>("translation-progress", (event) => {
      setProgress(event.payload);
    })
      .then((fn) => {
        if (disposed) fn();
        else unlisten = fn;
      })
      .catch(() => {});
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, []);

  useEffect(() => {
    return () => {
      originalTaskRef.current?.destroy().catch(() => {});
      translatedTaskRef.current?.destroy().catch(() => {});
    };
  }, []);

  const pageSlotsFor = (pane: Pane): PageSlot[] => {
    const { scroll, refs, pages } = panes[pane];
    const container = scroll.current;
    if (!container || pages === 0) return [];
    const base = container.getBoundingClientRect().top;
    const slots: PageSlot[] = [];
    for (let n = 1; n <= pages; n += 1) {
      const el = refs.current.get(n);
      if (!el) return [];
      slots.push({
        offset: el.getBoundingClientRect().top - base + container.scrollTop,
        height: el.offsetHeight,
      });
    }
    return slots;
  };

  const onPaneScroll = (pane: Pane) => {
    const container = panes[pane].scroll.current;
    if (!container) return;
    const slots = pageSlotsFor(pane);
    if (slots.length === 0) return;
    const position = pageAtOffset(slots, container.scrollTop, SCROLL_LINE);
    if (syncLock.current) return;
    setPage(position.page);
    if (view !== "compare" || !syncScroll) return;
    const other: Pane = pane === "original" ? "translated" : "original";
    const otherContainer = panes[other].scroll.current;
    const otherSlots = pageSlotsFor(other);
    if (!otherContainer || otherSlots.length === 0) return;
    withSyncLock(() => {
      scrollPaneTo(otherContainer, offsetForPosition(otherSlots, position, SCROLL_LINE));
    });
  };

  const goToPage = (target: number) => {
    const clamped = Math.min(Math.max(1, Math.trunc(target)), numPages || 1);
    setPage(clamped);
    if (view === "compare") {
      withSyncLock(() => {
        originalPageRefs.current
          .get(clamped)
          ?.scrollIntoView({ block: "start", behavior: "smooth" });
        translatedPageRefs.current
          .get(clamped)
          ?.scrollIntoView({ block: "start", behavior: "smooth" });
      }, SYNC_JUMP_GUARD_MS);
      return;
    }
    const refs = singlePane === "translated" ? translatedPageRefs : originalPageRefs;
    refs.current.get(clamped)?.scrollIntoView({ block: "start", behavior: "smooth" });
  };

  const zoomIn = () => setScale((s) => Math.min(MAX_SCALE, +(s + SCALE_STEP).toFixed(2)));
  const zoomOut = () => setScale((s) => Math.max(MIN_SCALE, +(s - SCALE_STEP).toFixed(2)));

  const switchView = useCallback(
    (next: View) => {
      if ((next === "translated" || next === "compare") && !translatedDoc) return;
      setView(next);
      setPage(1);
      scrollAllToTop();
    },
    [translatedDoc, scrollAllToTop],
  );

  const generateTranslated = useCallback(async () => {
    if (!filePath || generating) return;
    setGenerating(true);
    setGenError(null);
    setGenNotice(null);
    setProgress({ done: 0, total: 0, message: "正在准备…" });
    try {
      const result = await generateTranslation(filePath, paperInfo?.source_language);
      if (!result.complete || !result.translated_path) {
        setGenError(
          result.failures.length > 0
            ? `有 ${result.failures.length} 段翻译失败，可再次点击“生成译文”重试（已完成段落不会重复请求）`
            : "译文生成未完成",
        );
        return;
      }
      const base64 = await invoke<string>("read_pdf", { path: result.translated_path });
      const task = loadPdfFromBase64(base64);
      const loaded = await task.promise;
      translatedTaskRef.current?.destroy().catch(() => {});
      translatedTaskRef.current = task;
      setTranslatedDoc(loaded);
      setTranslatedPath(result.translated_path);
      setView("translated");
      setPage(1);
      setGenNotice(
        result.clipped_blocks > 0
          ? `译文已生成 · ${result.clipped_blocks} 段因空间不足被裁切`
          : result.cached_blocks === result.total_blocks && result.total_blocks > 0
            ? "已载入本地缓存的译文"
            : `译文已生成 · 共 ${result.translated_blocks} 段`,
      );
      scrollAllToTop();
    } catch (e) {
      setGenError(errorMessage(e));
    } finally {
      setGenerating(false);
      setProgress(null);
    }
  }, [filePath, generating, paperInfo, scrollAllToTop]);

  const exportTranslated = useCallback(async () => {
    if (!filePath || !translatedPath || exporting) return;
    setExporting(true);
    setGenError(null);
    setGenNotice(null);
    try {
      const saved = await invoke<string | null>("export_translated_paper", {
        path: filePath,
        translatedPath,
      });
      if (saved) setGenNotice(`译文已导出到 ${saved}`);
    } catch (e) {
      setGenError(errorMessage(e));
    } finally {
      setExporting(false);
    }
  }, [filePath, translatedPath, exporting]);

  const closeDocument = useCallback(() => {
    analysisSeq.current += 1;
    originalTaskRef.current?.destroy().catch(() => {});
    translatedTaskRef.current?.destroy().catch(() => {});
    originalTaskRef.current = null;
    translatedTaskRef.current = null;
    setOriginalDoc(null);
    setTranslatedDoc(null);
    setTranslatedPath(null);
    setView("original");
    setFilePath(null);
    setPage(1);
    setPaperInfo(null);
    setAnalysisError(null);
    setGenError(null);
    setGenNotice(null);
    setProgress(null);
  }, []);

  const title = filePath ? baseName(filePath) : "WaveReader";

  const paperStatus = (() => {
    if (!originalDoc) return null;
    if (analysisError) {
      return (
        <span className="paper-badge error" title={analysisError}>
          文本分析失败
        </span>
      );
    }
    if (!paperInfo) {
      return <span className="paper-badge pending">文本分析中…</span>;
    }
    if (!paperInfo.text_extractable) {
      return <span className="paper-badge scanned">扫描件 · 无法翻译</span>;
    }
    return (
      <span className="paper-badge ok">
        可翻译 · {languageName(paperInfo.source_language)} · {totalTextBlocks(paperInfo)} 段
      </span>
    );
  })();

  return (
    <div className="app">
      <header className="toolbar">
        <button className="btn primary" onClick={openDialog}>
          打开 PDF
        </button>
        <button className="btn" onClick={() => setSettingsOpen(true)}>
          设置
        </button>
        {originalDoc && (
          <button
            className="btn primary"
            onClick={generateTranslated}
            disabled={generating || !paperInfo?.text_extractable}
            title={
              paperInfo && !paperInfo.text_extractable
                ? "该论文没有可提取的文本"
                : undefined
            }
          >
            {generating ? "生成中…" : "生成译文"}
          </button>
        )}
        {translatedDoc && translatedPath && (
          <button
            className="btn"
            onClick={exportTranslated}
            disabled={exporting}
            title="将译文另存为 PDF"
          >
            {exporting ? "导出中…" : "导出译文"}
          </button>
        )}
        <span className="file-name" title={filePath ?? undefined}>
          {title}
        </span>

        {paperStatus}

        {translatedDoc && (
          <div className="view-toggle">
            <button
              className={"btn" + (view === "original" ? " active" : "")}
              onClick={() => switchView("original")}
            >
              原文
            </button>
            <button
              className={"btn" + (view === "translated" ? " active" : "")}
              onClick={() => switchView("translated")}
            >
              译文
            </button>
            <button
              className={"btn" + (view === "compare" ? " active" : "")}
              onClick={() => switchView("compare")}
              title={
                syncScroll
                  ? "对比视图：同步滚动已开启（可在设置中关闭）"
                  : "对比视图：同步滚动已关闭（可在设置中开启）"
              }
            >
              对比
            </button>
          </div>
        )}

        {activeDoc && (
          <div className="nav">
            <button className="btn" onClick={() => goToPage(page - 1)} disabled={page <= 1}>
              上一页
            </button>
            <input
              className="page-input"
              type="number"
              min={1}
              max={numPages}
              value={page}
              onChange={(e) => goToPage(Number(e.target.value))}
              aria-label="页码"
            />
            <span className="page-total">/ {numPages}</span>
            <button
              className="btn"
              onClick={() => goToPage(page + 1)}
              disabled={page >= numPages}
            >
              下一页
            </button>
            <span className="divider" />
            <button className="btn" onClick={zoomOut} disabled={scale <= MIN_SCALE} aria-label="缩小">
              −
            </button>
            <span className="zoom-label">{Math.round(scale * 100)}%</span>
            <button className="btn" onClick={zoomIn} disabled={scale >= MAX_SCALE} aria-label="放大">
              +
            </button>
            <span className="divider" />
            <button className="btn" onClick={closeDocument}>
              关闭
            </button>
          </div>
        )}
      </header>

      {error && (
        <div className="banner error" role="alert">
          <span>{error}</span>
          <button className="banner-close" onClick={() => setError(null)} aria-label="关闭">
            ×
          </button>
        </div>
      )}
      {loading && <div className="banner info">正在打开…</div>}
      {generating && (
        <div className="banner info">
          <span>
            {progress && progress.total > 0
              ? `${progress.message}（${progress.done}/${progress.total}）`
              : progress?.message ?? "正在生成译文…"}
          </span>
        </div>
      )}
      {genNotice && (
        <div className="banner success">
          <span>{genNotice}</span>
          <button className="banner-close" onClick={() => setGenNotice(null)} aria-label="关闭">
            ×
          </button>
        </div>
      )}
      {genError && (
        <div className="banner error" role="alert">
          <span>{genError}</span>
          <button className="banner-close" onClick={() => setGenError(null)} aria-label="关闭">
            ×
          </button>
        </div>
      )}

      <main className="reader">
        {!originalDoc ? (
          <div className={"empty-state" + (dragActive ? " drag" : "")}>
            <h1>WaveReader</h1>
            <p>打开一个文本型 PDF 论文开始阅读</p>
            <button className="btn primary large" onClick={openDialog}>
              选择 PDF
            </button>
            <p className="hint">或把 PDF 拖进窗口</p>

            {recent.length > 0 && (
              <div className="recent">
                <h2>最近打开</h2>
                <ul>
                  {recent.map((path) => (
                    <li key={path}>
                      <button className="recent-item" title={path} onClick={() => loadFromPath(path)}>
                        {baseName(path)}
                      </button>
                      <button
                        className="recent-remove"
                        title="移除"
                        onClick={() => removeRecent(path)}
                        aria-label="移除"
                      >
                        ×
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : view === "compare" && translatedDoc ? (
          <div className="compare">
            <div className="compare-pane">
              <span className="pane-tag">原文</span>
              <PdfPane
                doc={originalDoc}
                scale={scale}
                scrollRef={originalScrollRef}
                registerRef={registerOriginalRef}
                onScroll={() => onPaneScroll("original")}
                dragActive={dragActive}
              />
            </div>
            <div className="compare-divider" />
            <div className="compare-pane">
              <span className="pane-tag">译文</span>
              <PdfPane
                doc={translatedDoc}
                scale={scale}
                scrollRef={translatedScrollRef}
                registerRef={registerTranslatedRef}
                onScroll={() => onPaneScroll("translated")}
                dragActive={dragActive}
              />
            </div>
          </div>
        ) : activeDoc ? (
          <PdfPane
            doc={activeDoc}
            scale={scale}
            scrollRef={singlePane === "translated" ? translatedScrollRef : originalScrollRef}
            registerRef={singlePane === "translated" ? registerTranslatedRef : registerOriginalRef}
            onScroll={() => onPaneScroll(singlePane)}
            dragActive={dragActive}
          />
        ) : null}
      </main>

      {settingsOpen && (
        <SettingsPanel
          onClose={() => {
            setSettingsOpen(false);
            refreshSyncSetting();
          }}
          sourceLanguage={originalDoc ? paperInfo?.source_language : undefined}
        />
      )}
    </div>
  );
}
