// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { getCurrentWebview } from "@tauri-apps/api/webview";
import type { PDFDocumentProxy } from "pdfjs-dist";
import App from "./App";
import { loadPdfFromBase64 } from "./lib/pdf";
import type { PaperInfo } from "./lib/paper";
import type {
  CacheStatus,
  TranslationProgress,
  TranslationResult,
} from "./lib/translation";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));
vi.mock("@tauri-apps/api/event", () => ({ listen: vi.fn() }));
vi.mock("@tauri-apps/api/webview", () => ({ getCurrentWebview: vi.fn() }));
vi.mock("./lib/pdf", () => ({ loadPdfFromBase64: vi.fn() }));

const RECENT_KEY = "wavreader.recent";

type DragPayload =
  | { type: "enter" | "over" | "leave" }
  | { type: "drop"; paths: string[] };

type DragHandler = (event: { payload: DragPayload }) => void;
type ProgressListener = (event: {
  payload: { done: number; total: number; message: string };
}) => void;

interface SettingsFixture {
  engine: string;
  target_language: string;
  sync_scroll: boolean;
  has_deepl_key: boolean;
  llm_base_url: string;
  llm_model: string;
  has_llm_key: boolean;
}

interface CreatedPdfTask {
  base64: string;
  destroy: ReturnType<typeof vi.fn>;
  promise: Promise<PDFDocumentProxy>;
}

interface BackendOptions {
  pick?: () => string[] | Promise<string[]>;
  readPdf?: (path: string) => string | Promise<string>;
  openPaper?: (path: string) => PaperInfo | Promise<PaperInfo>;
  cacheStatus?: (path: string) => CacheStatus | Promise<CacheStatus>;
  generate?: (path: string, source: string | null) => Promise<TranslationResult>;
  exportTranslated?: (path: string, translatedPath: string) => Promise<string | null>;
}

const invokeMock = vi.mocked(invoke);
const pdfLoadMock = vi.mocked(loadPdfFromBase64);

let restoreScrollClamp: (() => void) | null = null;
let backend: BackendOptions = {};
let createdTasks: CreatedPdfTask[] = [];
let dragHandler: DragHandler | null = null;
const progressListeners: ProgressListener[] = [];

function settingsView(): SettingsFixture {
  return {
    engine: "deepl",
    target_language: "zh-CN",
    sync_scroll: false,
    has_deepl_key: false,
    llm_base_url: "",
    llm_model: "",
    has_llm_key: false,
  };
}

function defaultPaperInfo(): PaperInfo {
  return {
    page_count: 3,
    text_extractable: true,
    source_language: "en",
    pages: [
      { page_index: 0, text_block_count: 2 },
      { page_index: 1, text_block_count: 2 },
      { page_index: 2, text_block_count: 1 },
    ],
  };
}

function makeFakeDoc(label: string): PDFDocumentProxy {
  const page = {
    getViewport: ({ scale }: { scale: number }) => ({
      width: 100 * scale,
      height: 150 * scale,
    }),
    render: () => ({ promise: Promise.resolve(), cancel: () => {} }),
  };
  return {
    numPages: 3,
    label,
    getPage: vi.fn(() => Promise.resolve(page)),
  } as unknown as PDFDocumentProxy;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function installScrollClamp(maxForPane: (paneIndex: number) => number | null) {
  const descriptor = Object.getOwnPropertyDescriptor(Element.prototype, "scrollTop");
  if (!descriptor?.get || !descriptor.set) {
    throw new Error("scrollTop descriptor unavailable");
  }
  const values = new WeakMap<Element, number>();
  Object.defineProperty(Element.prototype, "scrollTop", {
    configurable: true,
    enumerable: descriptor.enumerable,
    get(this: Element) {
      return values.has(this) ? values.get(this)! : descriptor.get!.call(this);
    },
    set(this: Element, value: number) {
      const requested = Number(value) || 0;
      let next = requested;
      if (this instanceof HTMLElement && this.classList.contains("pdf-scroll")) {
        const panes = Array.from(document.querySelectorAll(".pdf-scroll"));
        const max = maxForPane(panes.indexOf(this));
        if (max !== null) next = Math.min(Math.max(0, requested), Math.max(0, max));
      }
      values.set(this, next);
    },
  });
  return () => {
    Object.defineProperty(Element.prototype, "scrollTop", descriptor);
  };
}

async function nextAnimationFrame() {
  await act(async () => {
    await new Promise<void>((resolve) => {
      if (typeof requestAnimationFrame === "function") {
        requestAnimationFrame(() => resolve());
      } else {
        window.setTimeout(resolve, 16);
      }
    });
  });
}

function setupBackend(options: BackendOptions = {}) {
  backend = { ...options };
  (
    invokeMock as unknown as {
      mockImplementation: (fn: (command: string, args?: unknown) => unknown) => void;
    }
  ).mockImplementation((command: string, args?: unknown) => {
    const input = (args ?? {}) as Record<string, unknown>;
    switch (command) {
      case "get_settings":
        return Promise.resolve(settingsView());
      case "read_pdf": {
        const path = String(input.path);
        return Promise.resolve().then(() =>
          backend.readPdf ? backend.readPdf(path) : `pdf:${path}`,
        );
      }
      case "open_paper": {
        const path = String(input.path);
        return Promise.resolve().then(() =>
          backend.openPaper ? backend.openPaper(path) : defaultPaperInfo(),
        );
      }
      case "translated_cache_status": {
        const path = String(input.path);
        return Promise.resolve().then(() =>
          backend.cacheStatus
            ? backend.cacheStatus(path)
            : { cached: false, translated_path: null, needs_rebuild: false },
        );
      }
      case "pick_pdfs":
        return Promise.resolve().then(() => (backend.pick ? backend.pick() : []));
      case "generate_translation": {
        const path = String(input.path);
        const source =
          input.source === null || input.source === undefined ? null : String(input.source);
        if (!backend.generate) throw new Error("unexpected generate_translation");
        return backend.generate(path, source);
      }
      case "export_translated_paper": {
        const path = String(input.path);
        const translatedPath = String(input.translatedPath);
        if (!backend.exportTranslated) throw new Error("unexpected export_translated_paper");
        return backend.exportTranslated(path, translatedPath);
      }
      default:
        throw new Error(`unexpected invoke ${command}`);
    }
  });
}

beforeEach(() => {
  localStorage.clear();
  invokeMock.mockReset();
  setupBackend();
  progressListeners.length = 0;
  vi.mocked(listen).mockReset();
  (
    vi.mocked(listen) as unknown as {
      mockImplementation: (fn: unknown) => void;
    }
  ).mockImplementation((_event: string, handler: ProgressListener) => {
    progressListeners.push(handler);
    return Promise.resolve(() => {
      const index = progressListeners.indexOf(handler);
      if (index >= 0) progressListeners.splice(index, 1);
    });
  });
  dragHandler = null;
  vi.mocked(getCurrentWebview).mockReset();
  (
    vi.mocked(getCurrentWebview) as unknown as {
      mockImplementation: (fn: unknown) => void;
    }
  ).mockImplementation(() => ({
    onDragDropEvent: (handler: DragHandler) => {
      dragHandler = handler;
      return Promise.resolve(() => {
        if (dragHandler === handler) dragHandler = null;
      });
    },
  }));
  createdTasks = [];
  pdfLoadMock.mockReset();
  pdfLoadMock.mockImplementation((base64: string) => {
    const destroy = vi.fn(() => Promise.resolve());
    const task: CreatedPdfTask = {
      base64,
      destroy,
      promise: Promise.resolve(makeFakeDoc(base64)),
    };
    createdTasks.push(task);
    return task as unknown as ReturnType<typeof loadPdfFromBase64>;
  });
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  restoreScrollClamp?.();
  restoreScrollClamp = null;
  cleanup();
});

async function renderApp() {
  const utils = render(<App />);
  await waitFor(() => expect(dragHandler).not.toBeNull());
  return utils;
}

function dropFiles(paths: string[]) {
  if (!dragHandler) throw new Error("drag handler not registered");
  act(() => {
    dragHandler!({ payload: { type: "drop", paths } });
  });
}

function toolbarButton(name: string): HTMLElement {
  const toolbar = document.querySelector(".toolbar");
  if (!toolbar) throw new Error("toolbar not found");
  return within(toolbar as HTMLElement).getByRole("button", { name });
}

function tabFileNames(): string[] {
  return screen
    .queryAllByRole("tab")
    .map((tab) => tab.querySelector(".tab-name")?.textContent ?? "");
}

function tabForFile(fileName: string): HTMLElement {
  const tab = screen
    .getAllByRole("tab")
    .find((element) => within(element).queryByText(fileName) !== null);
  if (!tab) throw new Error(`tab not found: ${fileName}`);
  return tab;
}

describe("App multi-tab shell", () => {
  it("opens multiple picked PDFs as tabs in order, activates the last, and adds via Tab Bar +", async () => {
    setupBackend({ pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"] });
    await renderApp();

    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(2));

    expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true");
    expect(tabForFile("Alpha.pdf").getAttribute("aria-selected")).toBe("false");
    const readPaths = invokeMock.mock.calls
      .filter(([command]) => command === "read_pdf")
      .map(([, args]) => (args as { path: string }).path);
    expect(readPaths).toEqual(["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"]);

    const tabBar = document.querySelector(".tab-bar") as HTMLElement;
    const toolbar = document.querySelector(".toolbar") as HTMLElement;
    expect(tabBar.compareDocumentPosition(toolbar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(toolbar).queryByText("Beta.pdf")).toBeNull();

    backend.pick = () => ["C:\\papers\\Gamma.pdf"];
    fireEvent.click(document.querySelector(".tab-add") as HTMLElement);
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf", "Gamma.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(3));
  });

  it("opens all valid dropped PDFs and summarises skipped files in one global warning", async () => {
    setupBackend({
      readPdf: (path) => {
        if (path.includes("bad.pdf")) return Promise.reject(new Error("无法读取文件"));
        return `pdf:${path}`;
      },
    });
    await renderApp();

    dropFiles([
      "C:\\papers\\One.pdf",
      "C:\\notes\\notes.txt",
      "C:\\papers\\bad.pdf",
      "C:\\papers\\Two.pdf",
    ]);
    await waitFor(() => expect(tabFileNames()).toEqual(["One.pdf", "Two.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(2));
    expect(tabForFile("Two.pdf").getAttribute("aria-selected")).toBe("true");

    const warning = await screen.findByText(/2 个文件无法打开：/);
    expect(warning.textContent).toContain("notes.txt");
    expect(warning.textContent).toContain("bad.pdf");
    expect((warning.textContent ?? "").indexOf("notes.txt")).toBeLessThan(
      (warning.textContent ?? "").indexOf("bad.pdf"),
    );
    expect(screen.queryByText("正在打开…")).toBeNull();

    const banner = warning.closest(".banner") as HTMLElement;
    fireEvent.click(within(banner).getByRole("button", { name: "关闭" }));
    await waitFor(() => expect(screen.queryByText(/个文件无法打开：/)).toBeNull());
  });

  it("keeps existing tabs unchanged when a drop opens nothing", async () => {
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf"],
      readPdf: (path) => {
        if (path.includes("broken.pdf")) {
          return Promise.reject(new Error("该文件不是有效的 PDF"));
        }
        return `pdf:${path}`;
      },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(1));
    const readsBefore = invokeMock.mock.calls.filter(
      ([command]) => command === "read_pdf",
    ).length;

    dropFiles(["C:\\notes\\readme.txt", "C:\\papers\\broken.pdf"]);
    await screen.findByText(/2 个文件无法打开：/);
    expect(tabFileNames()).toEqual(["Alpha.pdf"]);
    expect(tabForFile("Alpha.pdf").getAttribute("aria-selected")).toBe("true");
    expect(createdTasks).toHaveLength(1);
    expect(
      invokeMock.mock.calls.filter(([command]) => command === "read_pdf"),
    ).toHaveLength(readsBefore + 1);
    expect(screen.queryByText("选择 PDF")).toBeNull();
  });

  it("shows a global error when a drop in the empty state opens nothing", async () => {
    setupBackend({
      readPdf: () => Promise.reject(new Error("该文件不是有效的 PDF")),
    });
    await renderApp();

    dropFiles(["C:\\notes\\readme.txt", "C:\\papers\\broken.pdf"]);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("2 个文件无法打开：");
    expect(alert.textContent).toContain("broken.pdf");
    expect(tabFileNames()).toEqual([]);
    expect(screen.getByText("选择 PDF")).toBeTruthy();
  });

  it("shows toolbar open failures in the global error banner without adding a tab", async () => {
    setupBackend({
      pick: () => ["C:\\papers\\broken.pdf"],
      readPdf: () => Promise.reject(new Error("该文件不是有效的 PDF")),
    });
    await renderApp();

    fireEvent.click(toolbarButton("打开 PDF"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("1 个文件无法打开：");
    expect(alert.textContent).toContain("broken.pdf");
    expect(alert.textContent).toContain("该文件不是有效的 PDF");
    expect(tabFileNames()).toEqual([]);
    expect(screen.getByText("选择 PDF")).toBeTruthy();
  });

  it("activates an existing tab for a duplicate path without reloading", async () => {
    setupBackend({ pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"] });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(2));
    expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true");

    const readsBefore = invokeMock.mock.calls.filter(
      ([command]) => command === "read_pdf",
    ).length;
    const pdfLoadsBefore = createdTasks.length;

    backend.pick = () => ["c:/papers/alpha.pdf"];
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() =>
      expect(tabForFile("Alpha.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]);
    expect(
      invokeMock.mock.calls.filter(([command]) => command === "read_pdf"),
    ).toHaveLength(readsBefore);
    expect(createdTasks).toHaveLength(pdfLoadsBefore);
  });

  it("restores view, page, scale, scroll positions and notices when switching tabs", async () => {
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"],
      cacheStatus: (path) =>
        path.includes("Alpha.pdf")
          ? { cached: true, translated_path: "C:\\cache\\Alpha.pdf", needs_rebuild: false }
          : { cached: false, translated_path: null, needs_rebuild: false },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(3));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    expect(screen.queryByText("已找到本地译文，可切换到“译文”查看")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("已找到本地译文，可切换到“译文”查看");
    expect(screen.getByRole("button", { name: "原文" }).classList.contains("active")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "对比" }));
    await waitFor(() => expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(2));

    const panes = () =>
      Array.from(document.querySelectorAll(".pdf-scroll")) as HTMLDivElement[];
    panes()[0].scrollTop = 130;
    panes()[1].scrollTop = 260;

    fireEvent.click(screen.getByRole("button", { name: "放大" }));
    fireEvent.change(screen.getByLabelText("页码"), { target: { value: "2" } });
    expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("2");
    expect(screen.getByText("115%")).toBeTruthy();

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("1"),
    );
    expect(screen.getByText("100%")).toBeTruthy();
    expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "对比" })).toBeNull();
    expect(screen.queryByText("已找到本地译文，可切换到“译文”查看")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() => expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(2));
    await waitFor(() => {
      expect(panes()[0].scrollTop).toBe(130);
      expect(panes()[1].scrollTop).toBe(260);
    });
    expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("2");
    expect(screen.getByText("115%")).toBeTruthy();
    expect(screen.getByRole("button", { name: "对比" }).classList.contains("active")).toBe(true);
    expect(screen.getByText("已找到本地译文，可切换到“译文”查看")).toBeTruthy();
  });

  it("restores translated pane scroll after its document layout is ready, even past the old 120ms window", async () => {
    const translatedReady = deferred<void>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"],
      cacheStatus: (path) =>
        path.includes("Alpha.pdf")
          ? { cached: true, translated_path: "C:\\cache\\Alpha.pdf", needs_rebuild: false }
          : { cached: false, translated_path: null, needs_rebuild: false },
    });
    const defaultPdfLoad = pdfLoadMock.getMockImplementation();
    if (!defaultPdfLoad) throw new Error("missing pdf load mock");
    pdfLoadMock.mockImplementation((base64: string) => {
      if (!base64.includes("cache\\Alpha.pdf")) return defaultPdfLoad(base64);
      const destroy = vi.fn(() => Promise.resolve());
      const page = {
        getViewport: ({ scale }: { scale: number }) => ({
          width: 100 * scale,
          height: 150 * scale,
        }),
        render: () => ({ promise: Promise.resolve(), cancel: () => {} }),
      };
      const doc = {
        numPages: 3,
        label: base64,
        getPage: vi.fn(async () => {
          await translatedReady.promise;
          return page;
        }),
      } as unknown as PDFDocumentProxy;
      const task: CreatedPdfTask = {
        base64,
        destroy,
        promise: Promise.resolve(doc),
      };
      createdTasks.push(task);
      return task as unknown as ReturnType<typeof loadPdfFromBase64>;
    });

    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(3));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("已找到本地译文，可切换到“译文”查看");
    fireEvent.click(screen.getByRole("button", { name: "对比" }));
    await waitFor(() => expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(2));

    const scrollPanes = () =>
      Array.from(document.querySelectorAll(".pdf-scroll")) as HTMLDivElement[];
    scrollPanes()[0].scrollTop = 130;
    scrollPanes()[1].scrollTop = 260;

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() => expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(1));

    let layoutReady = { original: false, translated: false };
    restoreScrollClamp = installScrollClamp((paneIndex) => {
      if (paneIndex === 0) return layoutReady.original ? null : 0;
      if (paneIndex === 1) return layoutReady.translated ? null : 0;
      return null;
    });

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() => expect(document.querySelectorAll(".pdf-scroll")).toHaveLength(2));
    expect(scrollPanes()[0].scrollTop).toBe(0);
    expect(scrollPanes()[1].scrollTop).toBe(0);

    // Initial 0 scroll events must not overwrite the saved page while restoring.
    fireEvent.scroll(scrollPanes()[0]);
    fireEvent.scroll(scrollPanes()[1]);
    expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("1");

    layoutReady = { original: true, translated: false };
    await waitFor(() => expect(scrollPanes()[0].scrollTop).toBe(130));
    expect(scrollPanes()[1].scrollTop).toBe(0);

    // A slow layout must still restore after the old fixed 120ms window.
    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(scrollPanes()[0].scrollTop).toBe(130);
    expect(scrollPanes()[1].scrollTop).toBe(0);

    layoutReady = { original: true, translated: true };
    translatedReady.resolve();
    await waitFor(() => expect(scrollPanes()[1].scrollTop).toBe(260));
    expect(scrollPanes()[0].scrollTop).toBe(130);
    expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("1");

    scrollPanes()[0].scrollTop = 45;
    scrollPanes()[1].scrollTop = 75;
    fireEvent.scroll(scrollPanes()[1]);
    await waitFor(() =>
      expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("3"),
    );
    await nextAnimationFrame();
    await nextAnimationFrame();
    expect(scrollPanes()[0].scrollTop).toBe(45);
    expect(scrollPanes()[1].scrollTop).toBe(75);
  });

  it("closes tabs using right-then-left neighbours, destroys PDF tasks, and returns to empty state", async () => {
    setupBackend({
      pick: () => ["C:\\papers\\A.pdf", "C:\\papers\\B.pdf", "C:\\papers\\C.pdf"],
      cacheStatus: (path) =>
        path.includes("B.pdf")
          ? { cached: true, translated_path: "C:\\cache\\B.pdf", needs_rebuild: false }
          : { cached: false, translated_path: null, needs_rebuild: false },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["A.pdf", "B.pdf", "C.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(4));
    expect(tabForFile("C.pdf").getAttribute("aria-selected")).toBe("true");

    fireEvent.click(tabForFile("B.pdf"));
    await screen.findByText("已找到本地译文，可切换到“译文”查看");
    fireEvent.click(screen.getByRole("button", { name: "关闭 B.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["A.pdf", "C.pdf"]));
    expect(tabForFile("C.pdf").getAttribute("aria-selected")).toBe("true");

    const bTasks = createdTasks.filter((task) => task.base64.includes("B.pdf"));
    expect(bTasks).toHaveLength(2);
    for (const task of bTasks) expect(task.destroy).toHaveBeenCalled();
    for (const task of createdTasks.filter((item) => !item.base64.includes("B.pdf"))) {
      expect(task.destroy).not.toHaveBeenCalled();
    }

    fireEvent.click(screen.getByRole("button", { name: "关闭 C.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["A.pdf"]));
    expect(tabForFile("A.pdf").getAttribute("aria-selected")).toBe("true");

    fireEvent.click(toolbarButton("关闭"));
    await waitFor(() => expect(tabFileNames()).toEqual([]));
    expect(document.querySelector(".tab-bar")).toBeNull();
    expect(screen.getByText("WaveReader")).toBeTruthy();
    expect(screen.getByText("选择 PDF")).toBeTruthy();
    for (const task of createdTasks.filter((item) => item.base64.includes("A.pdf"))) {
      expect(task.destroy).toHaveBeenCalled();
    }
  });

  it("ignores a late read_pdf result after closing a loading tab", async () => {
    const read = deferred<string>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf"],
      readPdf: () => read.promise,
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf"]));
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.filter(([command]) => command === "read_pdf"),
      ).toHaveLength(1),
    );

    fireEvent.click(screen.getByRole("button", { name: "关闭 Alpha.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual([]));

    await act(async () => {
      read.resolve("pdf:late");
      await Promise.resolve();
    });
    expect(tabFileNames()).toEqual([]);
    expect(createdTasks).toHaveLength(0);
    expect(screen.getByText("选择 PDF")).toBeTruthy();
  });

  it("ignores late paper analysis and translated loading for a closed tab", async () => {
    const paper = deferred<PaperInfo>();
    const translatedRead = deferred<string>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf"],
      openPaper: () => paper.promise,
      cacheStatus: () => ({
        cached: true,
        translated_path: "C:\\cache\\Alpha.pdf",
        needs_rebuild: false,
      }),
      readPdf: (path) => (path.includes("cache") ? translatedRead.promise : `pdf:${path}`),
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf"]));
    await waitFor(() => expect(document.querySelector(".pdf-scroll")).not.toBeNull());
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.some(
          ([command, args]) =>
            command === "read_pdf" &&
            (args as { path: string }).path.includes("cache"),
        ),
      ).toBe(true),
    );

    fireEvent.click(screen.getByRole("button", { name: "关闭 Alpha.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual([]));

    await act(async () => {
      translatedRead.resolve("pdf:cache");
      paper.resolve(defaultPaperInfo());
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(tabFileNames()).toEqual([]);
    expect(createdTasks).toHaveLength(1);
    expect(screen.getByText("选择 PDF")).toBeTruthy();
  });

  it("closes the active tab with Ctrl+W, but ignores it while the tab is generating", async () => {
    const generation = deferred<TranslationResult>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"],
      generate: () => generation.promise,
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    const firstKey = new KeyboardEvent("keydown", {
      key: "w",
      ctrlKey: true,
      bubbles: true,
      cancelable: true,
    });
    act(() => {
      window.dispatchEvent(firstKey);
    });
    expect(firstKey.defaultPrevented).toBe(true);
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf"]));

    await waitFor(() =>
      expect((toolbarButton("生成译文") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(toolbarButton("生成译文"));
    await waitFor(() => {
      const close = screen.getByRole("button", {
        name: "关闭 Alpha.pdf",
      }) as HTMLButtonElement;
      expect(close.disabled).toBe(true);
      expect(close.getAttribute("title")).toBe("生成中…");
    });
    expect(within(tabForFile("Alpha.pdf")).getByTitle("生成中")).toBeTruthy();
    expect((toolbarButton("关闭") as HTMLButtonElement).disabled).toBe(true);

    const guardedKey = new KeyboardEvent("keydown", {
      key: "w",
      ctrlKey: true,
      bubbles: true,
      cancelable: true,
    });
    act(() => {
      window.dispatchEvent(guardedKey);
    });
    expect(guardedKey.defaultPrevented).toBe(true);
    expect(tabFileNames()).toEqual(["Alpha.pdf"]);

    await act(async () => {
      generation.resolve({
        translated_path: null,
        page_count: 3,
        total_blocks: 1,
        translated_blocks: 0,
        cached_blocks: 0,
        clipped_blocks: 0,
        failures: [{ page_index: 0, text: "x", error: "boom" }],
        complete: false,
      });
      await Promise.resolve();
    });
    await screen.findByText("有 1 段翻译失败，可再次点击“生成译文”重试（已完成段落不会重复请求）");

    const finalKey = new KeyboardEvent("keydown", {
      key: "w",
      ctrlKey: true,
      bubbles: true,
      cancelable: true,
    });
    act(() => {
      window.dispatchEvent(finalKey);
    });
    expect(finalKey.defaultPrevented).toBe(true);
    await waitFor(() => expect(tabFileNames()).toEqual([]));
    expect(screen.getByText("选择 PDF")).toBeTruthy();
  });

  it("opens a new tab from the recent list", async () => {
    localStorage.setItem(
      RECENT_KEY,
      JSON.stringify(["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"]),
    );
    setupBackend();
    await renderApp();

    expect(screen.getByText("最近打开")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Alpha.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(1));
    expect(screen.queryByText("最近打开")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "关闭 Alpha.pdf" }));
    await waitFor(() => expect(screen.getByText("最近打开")).toBeTruthy());
    const recentNames = Array.from(document.querySelectorAll(".recent-item")).map(
      (element) => element.textContent,
    );
    expect(recentNames[0]).toBe("Alpha.pdf");

    fireEvent.click(screen.getByRole("button", { name: "Beta.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["Beta.pdf"]));
  });
});

describe("App multi-tab translation and export isolation", () => {
  it("locks generation globally, routes progress/completion to the generating tab, and blocks closing it until done", async () => {
    const generation = deferred<TranslationResult>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"],
      generate: (path) => {
        if (!path.includes("Alpha.pdf")) {
          throw new Error(`unexpected generation for ${path}`);
        }
        return generation.promise;
      },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() =>
      expect((toolbarButton("生成译文") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(toolbarButton("生成译文"));
    await waitFor(() =>
      expect((toolbarButton("生成中…") as HTMLButtonElement).disabled).toBe(true),
    );

    expect(within(tabForFile("Alpha.pdf")).getByTitle("生成中")).toBeTruthy();
    expect(screen.getByText(/正在准备…/)).toBeTruthy();

    const alphaClose = screen.getByRole("button", {
      name: "关闭 Alpha.pdf",
    }) as HTMLButtonElement;
    expect(alphaClose.disabled).toBe(true);
    expect(alphaClose.getAttribute("title")).toBe("生成中…");
    const toolbarClose = toolbarButton("关闭") as HTMLButtonElement;
    expect(toolbarClose.disabled).toBe(true);
    expect(toolbarClose.getAttribute("title")).toBe("生成中…");
    const blockedKey = new KeyboardEvent("keydown", {
      key: "w",
      ctrlKey: true,
      bubbles: true,
      cancelable: true,
    });
    act(() => {
      window.dispatchEvent(blockedKey);
    });
    expect(blockedKey.defaultPrevented).toBe(true);
    expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]);

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    expect(within(tabForFile("Alpha.pdf")).getByTitle("生成中")).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "关闭 Beta.pdf" }) as HTMLButtonElement).disabled,
    ).toBe(false);
    expect((toolbarButton("关闭") as HTMLButtonElement).disabled).toBe(false);
    const betaGenerate = toolbarButton("生成译文") as HTMLButtonElement;
    expect(betaGenerate.disabled).toBe(true);
    expect(betaGenerate.getAttribute("title")).toBe("另一标签正在生成译文");
    fireEvent.click(betaGenerate);
    expect(
      invokeMock.mock.calls.filter(([command]) => command === "generate_translation"),
    ).toHaveLength(1);
    expect(screen.queryByText(/正在准备…/)).toBeNull();

    fireEvent.click(toolbarButton("下一页"));
    expect((screen.getByLabelText("页码") as HTMLInputElement).value).toBe("2");
    fireEvent.click(screen.getByRole("button", { name: "放大" }));
    expect(screen.getByText("115%")).toBeTruthy();

    expect(progressListeners.length).toBeGreaterThan(0);
    const progress: TranslationProgress = {
      done: 1,
      total: 2,
      message: "翻译第 1 页",
    };
    act(() => {
      for (const listener of [...progressListeners]) {
        listener({ payload: progress });
      }
    });
    expect(screen.queryByText(/翻译第 1 页/)).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("翻译第 1 页（1/2）");
    expect(screen.queryByText("译文已生成 · 共 2 段")).toBeNull();

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );

    await act(async () => {
      generation.resolve({
        translated_path: "C:\\cache\\Alpha-translated.pdf",
        page_count: 3,
        total_blocks: 2,
        translated_blocks: 2,
        cached_blocks: 0,
        clipped_blocks: 0,
        failures: [],
        complete: true,
      });
      await Promise.resolve();
    });
    await waitFor(() =>
      expect(
        createdTasks.some((task) => task.base64.includes("Alpha-translated.pdf")),
      ).toBe(true),
    );
    await waitFor(() =>
      expect((toolbarButton("生成译文") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(screen.queryByText(/译文已生成/)).toBeNull();
    expect(within(tabForFile("Alpha.pdf")).queryByTitle("生成中")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("译文已生成 · 共 2 段");
    expect(screen.getByRole("button", { name: "译文" }).classList.contains("active")).toBe(
      true,
    );
    const alphaCloseAfter = screen.getByRole("button", {
      name: "关闭 Alpha.pdf",
    }) as HTMLButtonElement;
    expect(alphaCloseAfter.disabled).toBe(false);
    fireEvent.click(alphaCloseAfter);
    await waitFor(() => expect(tabFileNames()).toEqual(["Beta.pdf"]));
    expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true");
  });

  it("releases the generation lock on failure, keeps errors on the generating tab, and still allows closing other tabs", async () => {
    const generation = deferred<TranslationResult>();
    setupBackend({
      pick: () => [
        "C:\\papers\\Alpha.pdf",
        "C:\\papers\\Beta.pdf",
        "C:\\papers\\Gamma.pdf",
      ],
      generate: (path) => {
        if (!path.includes("Alpha.pdf")) {
          throw new Error(`unexpected generation for ${path}`);
        }
        return generation.promise;
      },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() =>
      expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf", "Gamma.pdf"]),
    );
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() =>
      expect((toolbarButton("生成译文") as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(toolbarButton("生成译文"));
    await waitFor(() =>
      expect((toolbarButton("生成中…") as HTMLButtonElement).disabled).toBe(true),
    );

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    fireEvent.click(screen.getByRole("button", { name: "关闭 Gamma.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true");
    expect(within(tabForFile("Alpha.pdf")).getByTitle("生成中")).toBeTruthy();
    expect((toolbarButton("关闭") as HTMLButtonElement).disabled).toBe(false);

    await act(async () => {
      generation.reject(new Error("引擎不可用"));
      await Promise.resolve();
    });
    await waitFor(() =>
      expect((toolbarButton("生成译文") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(screen.queryByText("引擎不可用")).toBeNull();
    expect(within(tabForFile("Alpha.pdf")).queryByTitle("生成中")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("引擎不可用");
    const alphaClose = screen.getByRole("button", {
      name: "关闭 Alpha.pdf",
    }) as HTMLButtonElement;
    expect(alphaClose.disabled).toBe(false);
    fireEvent.click(alphaClose);
    await waitFor(() => expect(tabFileNames()).toEqual(["Beta.pdf"]));
  });

  it("isolates per-tab cache checks and cache-hit loads, ignores closed tabs, and keeps the Original view", async () => {
    const cacheA = deferred<CacheStatus>();
    const cacheB = deferred<CacheStatus>();
    const cacheC = deferred<CacheStatus>();
    const cacheReadA = deferred<string>();
    setupBackend({
      pick: () => [
        "C:\\papers\\Alpha.pdf",
        "C:\\papers\\Beta.pdf",
        "C:\\papers\\Gamma.pdf",
      ],
      cacheStatus: (path) => {
        if (path.includes("Alpha.pdf")) return cacheA.promise;
        if (path.includes("Beta.pdf")) return cacheB.promise;
        if (path.includes("Gamma.pdf")) return cacheC.promise;
        throw new Error(`unexpected cache path ${path}`);
      },
      readPdf: (path) => {
        if (path === "C:\\cache\\Alpha.pdf") return cacheReadA.promise;
        if (path.includes("cache")) throw new Error(`unexpected cache read ${path}`);
        return `pdf:${path}`;
      },
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() =>
      expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf", "Gamma.pdf"]),
    );
    await waitFor(() => expect(createdTasks).toHaveLength(3));
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.filter(([command]) => command === "translated_cache_status"),
      ).toHaveLength(3),
    );

    fireEvent.click(screen.getByRole("button", { name: "关闭 Gamma.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await act(async () => {
      cacheC.resolve({
        cached: true,
        translated_path: "C:\\cache\\Gamma.pdf",
        needs_rebuild: false,
      });
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(createdTasks).toHaveLength(3);
    expect(
      invokeMock.mock.calls.some(
        ([command, args]) =>
          command === "read_pdf" &&
          (args as { path: string }).path.includes("cache"),
      ),
    ).toBe(false);

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() =>
      expect(tabForFile("Alpha.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    await act(async () => {
      cacheA.resolve({
        cached: true,
        translated_path: "C:\\cache\\Alpha.pdf",
        needs_rebuild: false,
      });
    });
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.some(
          ([command, args]) =>
            command === "read_pdf" &&
            (args as { path: string }).path === "C:\\cache\\Alpha.pdf",
        ),
      ).toBe(true),
    );

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    await act(async () => {
      cacheB.resolve({ cached: false, translated_path: null, needs_rebuild: true });
      await Promise.resolve();
    });
    await screen.findByText("检测到旧版译文，请点击“生成译文”重新排版");
    expect(screen.queryByText("已找到本地译文，可切换到“译文”查看")).toBeNull();

    await act(async () => {
      cacheReadA.resolve("pdf:C:\\cache\\Alpha.pdf");
      await Promise.resolve();
      await Promise.resolve();
    });
    await waitFor(() =>
      expect(createdTasks.some((task) => task.base64.includes("cache\\Alpha.pdf"))).toBe(
        true,
      ),
    );
    expect(screen.getByText("检测到旧版译文，请点击“生成译文”重新排版")).toBeTruthy();
    expect(screen.queryByText("已找到本地译文，可切换到“译文”查看")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("已找到本地译文，可切换到“译文”查看");
    expect(screen.getByRole("button", { name: "原文" }).classList.contains("active")).toBe(
      true,
    );
    const translatedButton = screen.getByRole("button", {
      name: "译文",
    }) as HTMLButtonElement;
    expect(translatedButton.classList.contains("active")).toBe(false);

    fireEvent.click(tabForFile("Beta.pdf"));
    await screen.findByText("检测到旧版译文，请点击“生成译文”重新排版");
    expect(screen.queryByText("已找到本地译文，可切换到“译文”查看")).toBeNull();
    expect(screen.queryByRole("button", { name: "译文" })).toBeNull();
  });

  it("keeps export single-flight and attributed to the tab that started it", async () => {
    const exportDeferred = deferred<string | null>();
    const cachePathFor = (path: string) =>
      path.includes("Alpha") ? "C:\\cache\\Alpha.pdf" : "C:\\cache\\Beta.pdf";
    setupBackend({
      pick: () => [
        "C:\\papers\\Alpha.pdf",
        "C:\\papers\\Beta.pdf",
        "C:\\papers\\Gamma.pdf",
      ],
      cacheStatus: (path) =>
        path.includes("Gamma.pdf")
          ? { cached: false, translated_path: null, needs_rebuild: false }
          : {
              cached: true,
              translated_path: cachePathFor(path),
              needs_rebuild: false,
            },
      exportTranslated: () => exportDeferred.promise,
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() =>
      expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf", "Gamma.pdf"]),
    );
    await waitFor(() => expect(createdTasks).toHaveLength(5));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() =>
      expect(
        within(document.querySelector(".toolbar") as HTMLElement).queryByRole("button", {
          name: "导出译文",
        }),
      ).not.toBeNull(),
    );
    fireEvent.click(toolbarButton("导出译文"));
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.filter(([command]) => command === "export_translated_paper"),
      ).toHaveLength(1),
    );
    expect(
      invokeMock.mock.calls
        .filter(([command]) => command === "export_translated_paper")
        .map(([, args]) => args),
    ).toEqual([
      {
        path: "C:\\papers\\Alpha.pdf",
        translatedPath: "C:\\cache\\Alpha.pdf",
      },
    ]);
    expect((toolbarButton("导出中…") as HTMLButtonElement).disabled).toBe(true);

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    const betaExport = toolbarButton("导出译文") as HTMLButtonElement;
    expect(betaExport.disabled).toBe(true);
    expect(betaExport.getAttribute("title")).toBe("另一标签正在导出译文");
    fireEvent.click(betaExport);
    expect(
      invokeMock.mock.calls.filter(([command]) => command === "export_translated_paper"),
    ).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "关闭 Gamma.pdf" }));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true");

    await act(async () => {
      exportDeferred.resolve("D:\\out\\Alpha-translated.pdf");
      await Promise.resolve();
      await Promise.resolve();
    });
    await waitFor(() =>
      expect((toolbarButton("导出译文") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(screen.queryByText(/译文已导出到/)).toBeNull();
    expect(screen.getByText("已找到本地译文，可切换到“译文”查看")).toBeTruthy();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("译文已导出到 D:\\out\\Alpha-translated.pdf");
    expect((toolbarButton("导出译文") as HTMLButtonElement).disabled).toBe(false);
  });

  it("keeps export errors on the originating tab and releases the export lock", async () => {
    const exportDeferred = deferred<string | null>();
    setupBackend({
      pick: () => ["C:\\papers\\Alpha.pdf", "C:\\papers\\Beta.pdf"],
      cacheStatus: (path) => ({
        cached: true,
        translated_path: path.includes("Alpha")
          ? "C:\\cache\\Alpha.pdf"
          : "C:\\cache\\Beta.pdf",
        needs_rebuild: false,
      }),
      exportTranslated: () => exportDeferred.promise,
    });
    await renderApp();
    fireEvent.click(toolbarButton("打开 PDF"));
    await waitFor(() => expect(tabFileNames()).toEqual(["Alpha.pdf", "Beta.pdf"]));
    await waitFor(() => expect(createdTasks).toHaveLength(4));
    await waitFor(() => expect(screen.queryByText("正在打开…")).toBeNull());

    fireEvent.click(tabForFile("Alpha.pdf"));
    await waitFor(() =>
      expect(
        within(document.querySelector(".toolbar") as HTMLElement).queryByRole("button", {
          name: "导出译文",
        }),
      ).not.toBeNull(),
    );
    fireEvent.click(toolbarButton("导出译文"));
    await waitFor(() =>
      expect(
        invokeMock.mock.calls.filter(([command]) => command === "export_translated_paper"),
      ).toHaveLength(1),
    );

    fireEvent.click(tabForFile("Beta.pdf"));
    await waitFor(() =>
      expect(tabForFile("Beta.pdf").getAttribute("aria-selected")).toBe("true"),
    );
    expect((toolbarButton("导出译文") as HTMLButtonElement).disabled).toBe(true);

    await act(async () => {
      exportDeferred.reject(new Error("导出失败"));
      await Promise.resolve();
    });
    await waitFor(() =>
      expect((toolbarButton("导出译文") as HTMLButtonElement).disabled).toBe(false),
    );
    expect(screen.queryByText("导出失败")).toBeNull();

    fireEvent.click(tabForFile("Alpha.pdf"));
    await screen.findByText("导出失败");
    expect((toolbarButton("导出译文") as HTMLButtonElement).disabled).toBe(false);
  });
});
