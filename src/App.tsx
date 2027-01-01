import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { getCurrentWebview } from "@tauri-apps/api/webview";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { loadPdfFromBase64 } from "./lib/pdf";
import {
  languageName,
  openPaper,
  pickPdfs,
  totalTextBlocks,
  type PaperInfo,
} from "./lib/paper";
import {
  activateTab,
  addOrActivateTab,
  closeTab,
  findTabByPath,
  updateTab,
  type PaperTabBase,
  type PaperTabState,
} from "./lib/tabs";
import {
  generateTranslation,
  translationStatus,
  type TranslationProgress,
} from "./lib/translation";
import { getSettings } from "./lib/settings";
import { offsetForPosition, pageAtOffset, type PageSlot } from "./lib/scrollSync";
import { PaperTabs } from "./components/PaperTabs";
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
const RESTORE_TIMEOUT_MS = 2000;

type View = "original" | "translated" | "compare";
type Pane = "original" | "translated";

interface TabScroll {
  original: number;
  translated: number;
}

interface RestoreSession {
  tabId: string;
  targets: TabScroll;
  done: Record<Pane, boolean>;
  startedAt: number;
  cancelFrame: (() => void) | null;
  timeoutId: number | null;
}

interface PaperTab extends PaperTabBase {
  originalDoc: PDFDocumentProxy | null;
  translatedDoc: PDFDocumentProxy | null;
  translatedPath: string | null;
  view: View;
  page: number;
  scale: number;
  scroll: TabScroll;
  paperInfo: PaperInfo | null;
  analysisError: string | null;
  loading: boolean;
  generating: boolean;
  exporting: boolean;
  progress: TranslationProgress | null;
  genError: string | null;
  genNotice: string | null;
  error: string | null;
}

interface TabTasks {
  original?: ReturnType<typeof loadPdfFromBase64>;
  translated?: ReturnType<typeof loadPdfFromBase64>;
}

interface SkippedFile {
  path: string;
  message: string;
}

type LoadResult =
  | { status: "loaded" }
  | { status: "cancelled" }
  | { status: "failed"; error: string };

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

function isPdfPath(path: string): boolean {
  return /\.pdf$/i.test(path.trim());
}

function skippedSummary(skipped: SkippedFile[]): string {
  const details = skipped
    .map((item) => `${baseName(item.path)}（${item.message}）`)
    .join("、");
  return `${skipped.length} 个文件无法打开：${details}`;
}

function errorMessage(error: unknown): string {
  if (typeof error === "string") return error;
  if (error instanceof Error) return error.message;
  return String(error);
}

function nextSequence(map: Map<string, number>, id: string): number {
  const next = (map.get(id) ?? 0) + 1;
  map.set(id, next);
  return next;
}

function createPaperTab(id: string, path: string): PaperTab {
  return {
    id,
    path,
    fileName: baseName(path),
    originalDoc: null,
    translatedDoc: null,
    translatedPath: null,
    view: "original",
    page: 1,
    scale: 1,
    scroll: { original: 0, translated: 0 },
    paperInfo: null,
    analysisError: null,
    loading: true,
    generating: false,
    exporting: false,
    progress: null,
    genError: null,
    genNotice: null,
    error: null,
  };
}

function scrollPaneTo(container: HTMLDivElement, top: number) {
  const previous = container.style.scrollBehavior;
  container.style.scrollBehavior = "auto";
  container.scrollTop = Math.max(0, top);
  container.style.scrollBehavior = previous;
}

function renderedPanes(tab: PaperTab): Pane[] {
  if (tab.view === "compare" && tab.originalDoc && tab.translatedDoc) {
    return ["original", "translated"];
  }
  const single: Pane =
    tab.view === "translated" && tab.translatedDoc ? "translated" : "original";
  const doc = single === "translated" ? tab.translatedDoc : tab.originalDoc;
  return doc ? [single] : [];
}

function expectedPanes(tab: PaperTab): Pane[] {
  if (tab.view === "compare") return ["original", "translated"];
  if (tab.view === "translated") return ["translated"];
  return ["original"];
}

function pagesHaveLayout(refs: Map<number, HTMLDivElement>, numPages: number): boolean {
  for (let pageNumber = 1; pageNumber <= numPages; pageNumber += 1) {
    const canvas = refs.get(pageNumber)?.querySelector("canvas");
    if (!canvas || !canvas.style.height) return false;
  }
  return true;
}

function scheduleFrame(callback: () => void): () => void {
  if (typeof requestAnimationFrame === "function") {
    const id = requestAnimationFrame(() => callback());
    return () => cancelAnimationFrame(id);
  }
  const id = window.setTimeout(callback, 16);
  return () => window.clearTimeout(id);
}

export default function App() {
  const [tabState, setTabState] = useState<PaperTabState<PaperTab>>({
    tabs: [],
    activeId: null,
  });
  const tabStateRef = useRef(tabState);
  tabStateRef.current = tabState;

  const [openError, setOpenError] = useState<string | null>(null);
  const [dropWarning, setDropWarning] = useState<string | null>(null);
  const [recent, setRecent] = useState<string[]>(loadRecent);
  const [dragActive, setDragActive] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [syncScroll, setSyncScroll] = useState(false);
  const [exportInFlight, setExportInFlight] = useState(false);

  const originalScrollRef = useRef<HTMLDivElement>(null);
  const translatedScrollRef = useRef<HTMLDivElement>(null);
  const originalPageRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const translatedPageRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const syncLock = useRef(false);
  const restoreRef = useRef<RestoreSession | null>(null);
  const restoredScrollRef = useRef<Record<Pane, number | null>>({
    original: null,
    translated: null,
  });
  const tabSeqRef = useRef<Map<string, number>>(new Map());
  const tabTasksRef = useRef<Map<string, TabTasks>>(new Map());
  const tabIdRef = useRef(0);
  const exportInFlightRef = useRef(false);

  const commitTabState = useCallback((next: PaperTabState<PaperTab>) => {
    tabStateRef.current = next;
    setTabState(next);
  }, []);

  const isTabOpen = useCallback(
    (id: string) => tabStateRef.current.tabs.some((tab) => tab.id === id),
    [],
  );

  const cancelRestore = useCallback(() => {
    const session = restoreRef.current;
    if (!session) return;
    restoreRef.current = null;
    session.cancelFrame?.();
    if (session.timeoutId !== null) window.clearTimeout(session.timeoutId);
  }, []);

  const tickRestore = useCallback(
    function tickRestoreFrame() {
      const session = restoreRef.current;
      if (!session) return;
      const state = tabStateRef.current;
      if (state.activeId !== session.tabId) {
        cancelRestore();
        return;
      }
      const tab = state.tabs.find((item) => item.id === session.tabId);
      if (!tab) {
        cancelRestore();
        return;
      }
      for (const pane of renderedPanes(tab)) {
        if (session.done[pane]) continue;
        const container =
          pane === "original" ? originalScrollRef.current : translatedScrollRef.current;
        if (!container) continue;
        const target = session.targets[pane];
        const doc = pane === "original" ? tab.originalDoc : tab.translatedDoc;
        const refs = pane === "original" ? originalPageRefs.current : translatedPageRefs.current;
        const layoutReady =
          target <= 0 || pagesHaveLayout(refs, doc?.numPages ?? 0);
        if (!layoutReady) continue;
        scrollPaneTo(container, target);
        if (Math.abs(container.scrollTop - target) <= 1) {
          session.done[pane] = true;
          restoredScrollRef.current[pane] = target;
        }
      }
      if (expectedPanes(tab).every((pane) => session.done[pane])) {
        cancelRestore();
        return;
      }
      if (Date.now() - session.startedAt >= RESTORE_TIMEOUT_MS) {
        cancelRestore();
        return;
      }
      session.cancelFrame?.();
      session.cancelFrame = scheduleFrame(tickRestoreFrame);
    },
    [cancelRestore],
  );

  const startRestore = useCallback(
    (tab: PaperTab) => {
      cancelRestore();
      restoredScrollRef.current = { original: null, translated: null };
      const session: RestoreSession = {
        tabId: tab.id,
        targets: { ...tab.scroll },
        done: { original: false, translated: false },
        startedAt: Date.now(),
        cancelFrame: null,
        timeoutId: null,
      };
      restoreRef.current = session;
      session.timeoutId = window.setTimeout(() => {
        if (restoreRef.current === session) cancelRestore();
      }, RESTORE_TIMEOUT_MS);
      tickRestore();
    },
    [cancelRestore, tickRestore],
  );

  const updateTabById = useCallback(
    (id: string, updater: (tab: PaperTab) => PaperTab) => {
      const state = tabStateRef.current;
      const existing = state.tabs.find((tab) => tab.id === id);
      if (!existing) return;
      const updated = updater(existing);
      if (updated === existing) return;
      const next = updateTab(state, id, () => updated);
      tabStateRef.current = next;
      setTabState(next);
    },
    [],
  );

  const updateActiveTab = useCallback(
    (updater: (tab: PaperTab) => PaperTab) => {
      const state = tabStateRef.current;
      if (state.activeId) updateTabById(state.activeId, updater);
    },
    [updateTabById],
  );

  const captureActiveScroll = useCallback(
    (state: PaperTabState<PaperTab>): PaperTabState<PaperTab> => {
      if (!state.activeId) return state;
      const active = state.tabs.find((tab) => tab.id === state.activeId);
      if (!active) return state;
      const session = restoreRef.current;
      const pending = (pane: Pane) =>
        session !== null && session.tabId === active.id && !session.done[pane];
      const nextScroll: TabScroll = { ...active.scroll };
      if (originalScrollRef.current && !pending("original")) {
        nextScroll.original = originalScrollRef.current.scrollTop;
      }
      if (translatedScrollRef.current && !pending("translated")) {
        nextScroll.translated = translatedScrollRef.current.scrollTop;
      }
      if (
        nextScroll.original === active.scroll.original &&
        nextScroll.translated === active.scroll.translated
      ) {
        return state;
      }
      return updateTab(state, active.id, (tab) => ({ ...tab, scroll: nextScroll }));
    },
    [],
  );

  const destroyTabTasks = useCallback((id: string) => {
    const tasks = tabTasksRef.current.get(id);
    if (!tasks) return;
    tasks.original?.destroy().catch(() => {});
    tasks.translated?.destroy().catch(() => {});
    tabTasksRef.current.delete(id);
  }, []);

  const nextTabId = useCallback(() => {
    tabIdRef.current += 1;
    return `tab-${tabIdRef.current}`;
  }, []);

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

  const addRecent = useCallback(
    (path: string) => {
      updateRecent((prev) => [path, ...prev.filter((item) => item !== path)].slice(0, 10));
    },
    [updateRecent],
  );

  const refreshSyncSetting = useCallback(() => {
    getSettings()
      .then((loaded) => setSyncScroll(loaded.sync_scroll))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshSyncSetting();
  }, [refreshSyncSetting]);

  const scrollAllToTop = useCallback(() => {
    for (const ref of [originalScrollRef, translatedScrollRef]) {
      if (ref.current) scrollPaneTo(ref.current, 0);
    }
  }, []);

  const loadTab = useCallback(
    async (tabId: string, path: string): Promise<LoadResult> => {
      const seq = nextSequence(tabSeqRef.current, tabId);
      const isCurrent = () => tabSeqRef.current.get(tabId) === seq && isTabOpen(tabId);
      updateTabById(tabId, (tab) => ({ ...tab, loading: true, error: null }));
      let task: ReturnType<typeof loadPdfFromBase64> | null = null;
      try {
        const base64 = await invoke<string>("read_pdf", { path });
        if (!isCurrent()) return { status: "cancelled" };
        task = loadPdfFromBase64(base64);
        const existing = tabTasksRef.current.get(tabId) ?? {};
        existing.original?.destroy().catch(() => {});
        tabTasksRef.current.set(tabId, { ...existing, original: task });
        const loaded = await task.promise;
        if (!isCurrent()) {
          task.destroy().catch(() => {});
          return { status: "cancelled" };
        }
        updateTabById(tabId, (tab) => ({ ...tab, originalDoc: loaded, loading: false }));
        addRecent(path);
        openPaper(path)
          .then((info) => {
            if (isCurrent()) {
              updateTabById(tabId, (tab) => ({ ...tab, paperInfo: info }));
            }
          })
          .catch((e) => {
            if (isCurrent()) {
              updateTabById(tabId, (tab) => ({
                ...tab,
                analysisError: errorMessage(e),
              }));
            }
          });
        translationStatus(path)
          .then(async (status) => {
            if (!isCurrent()) return;
            if (status.needs_rebuild) {
              updateTabById(tabId, (tab) => ({
                ...tab,
                genNotice: "检测到旧版译文，请点击“生成译文”重新排版",
              }));
              return;
            }
            if (!status.cached || !status.translated_path) return;
            const translatedPath = status.translated_path;
            const translated = await invoke<string>("read_pdf", { path: translatedPath });
            if (!isCurrent()) return;
            const translatedTask = loadPdfFromBase64(translated);
            const tasks = tabTasksRef.current.get(tabId) ?? {};
            tasks.translated?.destroy().catch(() => {});
            tabTasksRef.current.set(tabId, { ...tasks, translated: translatedTask });
            const loadedTranslated = await translatedTask.promise;
            if (!isCurrent()) {
              translatedTask.destroy().catch(() => {});
              return;
            }
            updateTabById(tabId, (tab) => ({
              ...tab,
              translatedDoc: loadedTranslated,
              translatedPath,
              genNotice: "已找到本地译文，可切换到“译文”查看",
            }));
          })
          .catch((e) => {
            if (isCurrent()) {
              updateTabById(tabId, (tab) => ({ ...tab, genError: errorMessage(e) }));
            }
          });
        return { status: "loaded" };
      } catch (e) {
        task?.destroy().catch(() => {});
        if (!isCurrent()) return { status: "cancelled" };
        const message = errorMessage(e);
        updateTabById(tabId, (tab) => ({ ...tab, loading: false, error: message }));
        return { status: "failed", error: message };
      }
    },
    [addRecent, isTabOpen, updateTabById],
  );

  const openPaths = useCallback(
    async (rawPaths: string[]): Promise<SkippedFile[]> => {
      const skippedEntries: Array<{ order: number; path: string; message: string }> = [];
      const targets: Array<{ tabId: string }> = [];
      const pending: Array<{ tabId: string; path: string; order: number }> = [];
      const originalActive = tabStateRef.current.activeId;
      let state = captureActiveScroll(tabStateRef.current);

      rawPaths.forEach((rawPath, order) => {
        const path = typeof rawPath === "string" ? rawPath.trim() : "";
        if (!path) return;
        const existing = findTabByPath(state, path);
        if (existing) {
          state = activateTab(state, existing.id);
          targets.push({ tabId: existing.id });
          return;
        }
        if (!isPdfPath(path)) {
          skippedEntries.push({ order, path, message: "不是 PDF 文件" });
          return;
        }
        const tabId = nextTabId();
        const result = addOrActivateTab(state, createPaperTab(tabId, path));
        state = result.state;
        targets.push({ tabId });
        pending.push({ tabId, path, order });
      });
      commitTabState(state);

      if (pending.length > 0) {
        const results = await Promise.all(
          pending.map((item) =>
            loadTab(item.tabId, item.path).then((result) => ({ ...result, ...item })),
          ),
        );
        const failedIds = new Set<string>();
        for (const result of results) {
          if (result.status === "failed") {
            failedIds.add(result.tabId);
            skippedEntries.push({
              order: result.order,
              path: result.path,
              message: result.error,
            });
          }
        }
        if (failedIds.size > 0) {
          let currentState = captureActiveScroll(tabStateRef.current);
          const activeWasFailed =
            currentState.activeId !== null && failedIds.has(currentState.activeId);
          for (const id of failedIds) {
            if (currentState.tabs.some((tab) => tab.id === id)) {
              currentState = closeTab(currentState, id);
            }
          }
          if (activeWasFailed) {
            const lastRemainingTarget = [...targets]
              .reverse()
              .find((target) => currentState.tabs.some((tab) => tab.id === target.tabId));
            const fallbackId =
              lastRemainingTarget?.tabId ??
              (originalActive &&
              currentState.tabs.some((tab) => tab.id === originalActive)
                ? originalActive
                : null);
            if (fallbackId) currentState = activateTab(currentState, fallbackId);
          }
          for (const id of failedIds) {
            nextSequence(tabSeqRef.current, id);
            destroyTabTasks(id);
          }
          commitTabState(currentState);
        }
      }

      skippedEntries.sort((a, b) => a.order - b.order);
      return skippedEntries.map(({ path, message }) => ({ path, message }));
    },
    [captureActiveScroll, commitTabState, destroyTabTasks, loadTab, nextTabId],
  );

  const openDialog = useCallback(async () => {
    setOpenError(null);
    setDropWarning(null);
    try {
      const paths = await pickPdfs();
      if (paths.length === 0) return;
      const skipped = await openPaths(paths);
      if (skipped.length > 0) setOpenError(skippedSummary(skipped));
    } catch (e) {
      setOpenError(errorMessage(e));
    }
  }, [openPaths]);

  const openRecent = useCallback(
    async (path: string) => {
      setOpenError(null);
      const skipped = await openPaths([path]);
      if (skipped.length > 0) setOpenError(skippedSummary(skipped));
    },
    [openPaths],
  );

  const removeRecent = useCallback(
    (path: string) => {
      updateRecent((prev) => prev.filter((item) => item !== path));
    },
    [updateRecent],
  );

  const selectTab = useCallback(
    (id: string) => {
      const state = tabStateRef.current;
      if (state.activeId === id) return;
      if (!state.tabs.some((tab) => tab.id === id)) return;
      const saved = captureActiveScroll(state);
      const next = activateTab(saved, id);
      commitTabState(next);
    },
    [captureActiveScroll, commitTabState],
  );

  const closeTabById = useCallback(
    (id: string) => {
      const state = tabStateRef.current;
      const target = state.tabs.find((tab) => tab.id === id);
      if (!target) return;
      if (target.generating) return;
      const saved = captureActiveScroll(state);
      const next = closeTab(saved, id);
      nextSequence(tabSeqRef.current, id);
      destroyTabTasks(id);
      commitTabState(next);
    },
    [captureActiveScroll, commitTabState, destroyTabTasks],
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
          const paths = payload.paths;
          if (paths.length === 0) return;
          setOpenError(null);
          setDropWarning(null);
          void openPaths(paths)
            .then((skipped) => {
              if (skipped.length === 0) return;
              const summary = skippedSummary(skipped);
              if (tabStateRef.current.tabs.length === 0) setOpenError(summary);
              else setDropWarning(summary);
            })
            .catch((e) => setOpenError(errorMessage(e)));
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
  }, [openPaths]);

  useEffect(() => {
    let unlisten: (() => void) | undefined;
    let disposed = false;
    listen<TranslationProgress>("translation-progress", (event) => {
      const target = tabStateRef.current.tabs.find((tab) => tab.generating);
      if (!target) return;
      updateTabById(target.id, (tab) => ({ ...tab, progress: event.payload }));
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
  }, [updateTabById]);

  useEffect(() => {
    return () => {
      for (const tasks of tabTasksRef.current.values()) {
        tasks.original?.destroy().catch(() => {});
        tasks.translated?.destroy().catch(() => {});
      }
      tabTasksRef.current.clear();
    };
  }, []);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
      if (event.key.toLowerCase() !== "w") return;
      const state = tabStateRef.current;
      const active = state.tabs.find((tab) => tab.id === state.activeId);
      if (!active) return;
      event.preventDefault();
      if (active.generating) return;
      closeTabById(active.id);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [closeTabById]);

  const tabs = tabState.tabs;
  const activeId = tabState.activeId;
  const activeTab = tabs.find((tab) => tab.id === activeId) ?? null;

  useLayoutEffect(() => {
    if (!activeId) {
      cancelRestore();
      return;
    }
    const tab = tabStateRef.current.tabs.find((item) => item.id === activeId);
    if (!tab) return;
    startRestore(tab);
    return () => {
      cancelRestore();
    };
  }, [activeId, cancelRestore, startRestore]);

  const originalDoc = activeTab?.originalDoc ?? null;
  const translatedDoc = activeTab?.translatedDoc ?? null;
  const view = activeTab?.view ?? "original";
  const scale = activeTab?.scale ?? 1;
  const page = activeTab?.page ?? 1;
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

  const registerOriginalRef = useCallback((pageNumber: number, el: HTMLDivElement | null) => {
    if (el) originalPageRefs.current.set(pageNumber, el);
    else originalPageRefs.current.delete(pageNumber);
  }, []);

  const registerTranslatedRef = useCallback((pageNumber: number, el: HTMLDivElement | null) => {
    if (el) translatedPageRefs.current.set(pageNumber, el);
    else translatedPageRefs.current.delete(pageNumber);
  }, []);

  const withSyncLock = (action: () => void, duration = SYNC_GUARD_MS) => {
    syncLock.current = true;
    action();
    window.setTimeout(() => {
      syncLock.current = false;
    }, duration);
  };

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
    const state = tabStateRef.current;
    const session = restoreRef.current;
    if (session && session.tabId === state.activeId && !session.done[pane]) return;
    const container = panes[pane].scroll.current;
    if (!container) return;
    const slots = pageSlotsFor(pane);
    if (slots.length === 0) return;
    const restoredTarget = restoredScrollRef.current[pane];
    if (restoredTarget !== null) {
      restoredScrollRef.current[pane] = null;
      if (Math.abs(container.scrollTop - restoredTarget) <= 1) return;
    }
    const position = pageAtOffset(slots, container.scrollTop, SCROLL_LINE);
    if (syncLock.current) return;
    const active = state.tabs.find((tab) => tab.id === state.activeId);
    if (!active) return;
    if (active.page !== position.page) {
      updateTabById(active.id, (tab) => ({ ...tab, page: position.page }));
    }
    if (active.view !== "compare" || !syncScroll) return;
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
    const state = tabStateRef.current;
    const active = state.tabs.find((tab) => tab.id === state.activeId);
    if (!active) return;
    if (active.page !== clamped) {
      updateTabById(active.id, (tab) => ({ ...tab, page: clamped }));
    }
    if (active.view === "compare") {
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
    const pane: Pane =
      active.view === "translated" && active.translatedDoc ? "translated" : "original";
    const refs = pane === "translated" ? translatedPageRefs : originalPageRefs;
    refs.current.get(clamped)?.scrollIntoView({ block: "start", behavior: "smooth" });
  };

  const zoomIn = () =>
    updateActiveTab((tab) => {
      const next = Math.min(MAX_SCALE, +(tab.scale + SCALE_STEP).toFixed(2));
      return next === tab.scale ? tab : { ...tab, scale: next };
    });

  const zoomOut = () =>
    updateActiveTab((tab) => {
      const next = Math.max(MIN_SCALE, +(tab.scale - SCALE_STEP).toFixed(2));
      return next === tab.scale ? tab : { ...tab, scale: next };
    });

  const switchView = useCallback(
    (next: View) => {
      const state = tabStateRef.current;
      const active = state.tabs.find((tab) => tab.id === state.activeId);
      if (!active) return;
      if ((next === "translated" || next === "compare") && !active.translatedDoc) return;
      cancelRestore();
      restoredScrollRef.current = { original: null, translated: null };
      updateTabById(active.id, (tab) => ({
        ...tab,
        view: next,
        page: 1,
        scroll: { original: 0, translated: 0 },
      }));
      scrollAllToTop();
    },
    [cancelRestore, scrollAllToTop, updateTabById],
  );

  const generateTranslated = useCallback(async () => {
    const state = tabStateRef.current;
    const active = state.tabs.find((tab) => tab.id === state.activeId);
    if (!active || state.tabs.some((tab) => tab.generating)) return;
    const tabId = active.id;
    const path = active.path;
    const sourceLanguage = active.paperInfo?.source_language;
    updateTabById(tabId, (tab) => ({
      ...tab,
      generating: true,
      genError: null,
      genNotice: null,
      progress: { done: 0, total: 0, message: "正在准备…" },
    }));
    try {
      const result = await generateTranslation(path, sourceLanguage);
      if (!isTabOpen(tabId)) return;
      if (!result.complete || !result.translated_path) {
        updateTabById(tabId, (tab) => ({
          ...tab,
          genError:
            result.failures.length > 0
              ? `有 ${result.failures.length} 段翻译失败，可再次点击“生成译文”重试（已完成段落不会重复请求）`
              : "译文生成未完成",
        }));
        return;
      }
      const base64 = await invoke<string>("read_pdf", { path: result.translated_path });
      if (!isTabOpen(tabId)) return;
      const task = loadPdfFromBase64(base64);
      const existing = tabTasksRef.current.get(tabId) ?? {};
      existing.translated?.destroy().catch(() => {});
      tabTasksRef.current.set(tabId, { ...existing, translated: task });
      const loaded = await task.promise;
      if (!isTabOpen(tabId)) {
        task.destroy().catch(() => {});
        return;
      }
      updateTabById(tabId, (tab) => ({
        ...tab,
        translatedDoc: loaded,
        translatedPath: result.translated_path,
        view: "translated",
        page: 1,
        scroll: { original: 0, translated: 0 },
        genNotice:
          result.clipped_blocks > 0
            ? `译文已生成 · ${result.clipped_blocks} 段因空间不足被裁切`
            : result.cached_blocks === result.total_blocks && result.total_blocks > 0
              ? "已载入本地缓存的译文"
              : `译文已生成 · 共 ${result.translated_blocks} 段`,
      }));
      if (tabStateRef.current.activeId === tabId) {
        cancelRestore();
        restoredScrollRef.current = { original: null, translated: null };
        scrollAllToTop();
      }
    } catch (e) {
      if (isTabOpen(tabId)) {
        updateTabById(tabId, (tab) => ({ ...tab, genError: errorMessage(e) }));
      }
    } finally {
      if (isTabOpen(tabId)) {
        updateTabById(tabId, (tab) => ({ ...tab, generating: false, progress: null }));
      }
    }
  }, [cancelRestore, isTabOpen, scrollAllToTop, updateTabById]);

  const exportTranslated = useCallback(async () => {
    const state = tabStateRef.current;
    const active = state.tabs.find((tab) => tab.id === state.activeId);
    if (
      !active ||
      !active.translatedPath ||
      exportInFlightRef.current ||
      state.tabs.some((tab) => tab.exporting)
    ) {
      return;
    }
    const tabId = active.id;
    const path = active.path;
    const translatedPath = active.translatedPath;
    exportInFlightRef.current = true;
    setExportInFlight(true);
    updateTabById(tabId, (tab) => ({
      ...tab,
      exporting: true,
      genError: null,
      genNotice: null,
    }));
    try {
      const saved = await invoke<string | null>("export_translated_paper", {
        path,
        translatedPath,
      });
      if (saved && isTabOpen(tabId)) {
        updateTabById(tabId, (tab) => ({ ...tab, genNotice: `译文已导出到 ${saved}` }));
      }
    } catch (e) {
      if (isTabOpen(tabId)) {
        updateTabById(tabId, (tab) => ({ ...tab, genError: errorMessage(e) }));
      }
    } finally {
      exportInFlightRef.current = false;
      setExportInFlight(false);
      if (isTabOpen(tabId)) {
        updateTabById(tabId, (tab) => ({ ...tab, exporting: false }));
      }
    }
  }, [isTabOpen, updateTabById]);

  const paperStatus = (() => {
    if (!activeTab?.originalDoc) return null;
    if (activeTab.analysisError) {
      return (
        <span className="paper-badge error" title={activeTab.analysisError}>
          文本分析失败
        </span>
      );
    }
    if (!activeTab.paperInfo) {
      return <span className="paper-badge pending">文本分析中…</span>;
    }
    if (!activeTab.paperInfo.text_extractable) {
      return <span className="paper-badge scanned">扫描件 · 无法翻译</span>;
    }
    return (
      <span className="paper-badge ok">
        可翻译 · {languageName(activeTab.paperInfo.source_language)} ·{" "}
        {totalTextBlocks(activeTab.paperInfo)} 段
      </span>
    );
  })();

  const generatingTab = tabs.find((tab) => tab.generating) ?? null;
  const otherTabGenerating = generatingTab !== null && generatingTab.id !== activeTab?.id;
  const exportingTab = tabs.find((tab) => tab.exporting) ?? null;
  const exportDisabled = exportInFlight || exportingTab !== null;
  const exportInOtherTab = exportInFlight && !activeTab?.exporting;
  const generateDisabled =
    !activeTab ||
    activeTab.generating ||
    otherTabGenerating ||
    !activeTab.paperInfo?.text_extractable;

  return (
    <div className="app">
      {tabs.length > 0 && (
        <PaperTabs
          tabs={tabs.map((tab) => ({
            id: tab.id,
            fileName: tab.fileName,
            path: tab.path,
            generating: tab.generating,
          }))}
          activeId={activeId}
          onSelect={selectTab}
          onClose={closeTabById}
          onAdd={() => void openDialog()}
        />
      )}
      <header className="toolbar">
        <button className="btn primary" onClick={() => void openDialog()}>
          打开 PDF
        </button>
        <button className="btn" onClick={() => setSettingsOpen(true)}>
          设置
        </button>
        {activeTab?.originalDoc && (
          <button
            className="btn primary"
            onClick={() => void generateTranslated()}
            disabled={generateDisabled}
            title={
              activeTab.generating
                ? "生成中…"
                : otherTabGenerating
                  ? "另一标签正在生成译文"
                  : activeTab.paperInfo && !activeTab.paperInfo.text_extractable
                    ? "该论文没有可提取的文本"
                    : undefined
            }
          >
            {activeTab.generating ? "生成中…" : "生成译文"}
          </button>
        )}
        {activeTab?.translatedDoc && activeTab.translatedPath && (
          <button
            className="btn"
            onClick={() => void exportTranslated()}
            disabled={exportDisabled}
            title={
              activeTab.exporting
                ? "导出中…"
                : exportInOtherTab
                  ? "另一标签正在导出译文"
                  : "将译文另存为 PDF"
            }
          >
            {activeTab.exporting ? "导出中…" : "导出译文"}
          </button>
        )}

        {paperStatus}

        {activeTab?.translatedDoc && (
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

        {activeDoc && activeTab && (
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
            <button
              className="btn"
              onClick={zoomOut}
              disabled={scale <= MIN_SCALE}
              aria-label="缩小"
            >
              −
            </button>
            <span className="zoom-label">{Math.round(scale * 100)}%</span>
            <button
              className="btn"
              onClick={zoomIn}
              disabled={scale >= MAX_SCALE}
              aria-label="放大"
            >
              +
            </button>
            <span className="divider" />
            <button
              className="btn"
              onClick={() => closeTabById(activeTab.id)}
              disabled={activeTab.generating}
              title={activeTab.generating ? "生成中…" : undefined}
            >
              关闭
            </button>
          </div>
        )}
      </header>

      {openError && (
        <div className="banner error" role="alert">
          <span>{openError}</span>
          <button className="banner-close" onClick={() => setOpenError(null)} aria-label="关闭">
            ×
          </button>
        </div>
      )}
      {dropWarning && (
        <div className="banner warning" role="alert">
          <span>{dropWarning}</span>
          <button className="banner-close" onClick={() => setDropWarning(null)} aria-label="关闭">
            ×
          </button>
        </div>
      )}
      {activeTab?.error && (
        <div className="banner error" role="alert">
          <span>{activeTab.error}</span>
          <button
            className="banner-close"
            onClick={() => updateTabById(activeTab.id, (tab) => ({ ...tab, error: null }))}
            aria-label="关闭"
          >
            ×
          </button>
        </div>
      )}
      {activeTab?.loading && <div className="banner info">正在打开…</div>}
      {activeTab?.generating && (
        <div className="banner info">
          <span>
            {activeTab.progress && activeTab.progress.total > 0
              ? `${activeTab.progress.message}（${activeTab.progress.done}/${activeTab.progress.total}）`
              : activeTab.progress?.message ?? "正在生成译文…"}
          </span>
        </div>
      )}
      {activeTab?.genNotice && (
        <div className="banner success">
          <span>{activeTab.genNotice}</span>
          <button
            className="banner-close"
            onClick={() => updateTabById(activeTab.id, (tab) => ({ ...tab, genNotice: null }))}
            aria-label="关闭"
          >
            ×
          </button>
        </div>
      )}
      {activeTab?.genError && (
        <div className="banner error" role="alert">
          <span>{activeTab.genError}</span>
          <button
            className="banner-close"
            onClick={() => updateTabById(activeTab.id, (tab) => ({ ...tab, genError: null }))}
            aria-label="关闭"
          >
            ×
          </button>
        </div>
      )}

      <main className="reader">
        {tabs.length === 0 ? (
          <div className={"empty-state" + (dragActive ? " drag" : "")}>
            <h1>WaveReader</h1>
            <p>打开一个文本型 PDF 论文开始阅读</p>
            <button className="btn primary large" onClick={() => void openDialog()}>
              选择 PDF
            </button>
            <p className="hint">或把 PDF 拖进窗口</p>

            {recent.length > 0 && (
              <div className="recent">
                <h2>最近打开</h2>
                <ul>
                  {recent.map((path) => (
                    <li key={path}>
                      <button
                        className="recent-item"
                        title={path}
                        onClick={() => void openRecent(path)}
                      >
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
        ) : activeTab?.view === "compare" && activeTab.originalDoc && activeTab.translatedDoc ? (
          <div className="compare">
            <div className="compare-pane">
              <span className="pane-tag">原文</span>
              <PdfPane
                key={`original-${activeTab?.id ?? ""}`}
                doc={activeTab.originalDoc}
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
                key={`translated-${activeTab?.id ?? ""}`}
                doc={activeTab.translatedDoc}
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
            key={`single-${activeTab?.id ?? ""}`}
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
          sourceLanguage={activeTab?.originalDoc ? activeTab.paperInfo?.source_language : undefined}
        />
      )}
    </div>
  );
}
