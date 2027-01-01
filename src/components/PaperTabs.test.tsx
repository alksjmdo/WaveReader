// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { PaperTabs, type PaperTabItem } from "./PaperTabs";

const TABS: PaperTabItem[] = [
  {
    id: "a",
    fileName: "alpha.pdf",
    path: "C:\\Papers\\alpha.pdf",
    generating: false,
  },
  {
    id: "b",
    fileName: "a-very-long-paper-name.pdf",
    path: "C:\\Papers\\a-very-long-paper-name.pdf",
    generating: true,
  },
];

afterEach(() => {
  cleanup();
});

describe("PaperTabs", () => {
  it("renders tabs with filenames, full-path tooltips, and active state", () => {
    render(<PaperTabs tabs={TABS} activeId="a" onSelect={() => {}} onClose={() => {}} onAdd={() => {}} />);

    expect(screen.getByRole("tablist", { name: "Paper Tab 栏" })).toBeTruthy();
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(2);
    expect(tabs[0].textContent).toContain("alpha.pdf");
    expect(tabs[0].getAttribute("title")).toBe("C:\\Papers\\alpha.pdf");
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    expect(tabs[0].closest(".tab")?.classList.contains("active")).toBe(true);

    expect(tabs[1].textContent).toContain("a-very-long-paper-name.pdf");
    expect(tabs[1].getAttribute("title")).toBe("C:\\Papers\\a-very-long-paper-name.pdf");
    expect(tabs[1].getAttribute("aria-selected")).toBe("false");
    expect(tabs[1].closest(".tab")?.classList.contains("active")).toBe(false);
  });

  it("calls select, close, and add callbacks", () => {
    const onSelect = vi.fn();
    const onClose = vi.fn();
    const onAdd = vi.fn();
    render(
      <PaperTabs tabs={TABS} activeId="a" onSelect={onSelect} onClose={onClose} onAdd={onAdd} />,
    );

    fireEvent.click(screen.getAllByRole("tab")[0]);
    expect(onSelect).toHaveBeenCalledWith("a");

    fireEvent.click(screen.getByRole("button", { name: "关闭 alpha.pdf" }));
    expect(onClose).toHaveBeenCalledWith("a");

    fireEvent.click(screen.getByRole("button", { name: "打开 PDF" }));
    expect(onAdd).toHaveBeenCalledTimes(1);
  });

  it("shows a generating indicator and disables close for a generating tab", () => {
    const onClose = vi.fn();
    render(
      <PaperTabs tabs={TABS} activeId="a" onSelect={() => {}} onClose={onClose} onAdd={() => {}} />,
    );

    const generating = screen.getByTitle("生成中");
    expect(generating.textContent).toContain("生成中");

    const close = screen.getByRole("button", {
      name: "关闭 a-very-long-paper-name.pdf",
    }) as HTMLButtonElement;
    expect(close.disabled).toBe(true);
    expect(close.getAttribute("title")).toBe("生成中…");
    fireEvent.click(close);
    expect(onClose).not.toHaveBeenCalled();

    const normalClose = screen.getByRole("button", {
      name: "关闭 alpha.pdf",
    }) as HTMLButtonElement;
    expect(normalClose.disabled).toBe(false);
  });
});
