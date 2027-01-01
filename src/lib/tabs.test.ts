import { describe, expect, it, vi } from "vitest";
import {
  activateTab,
  addOrActivateTab,
  closeTab,
  findTabByPath,
  normalizePathKey,
  updateTab,
  type PaperTabBase,
  type PaperTabState,
} from "./tabs";

interface TestTab extends PaperTabBase {
  page: number;
}

function tab(id: string, path: string, page = 1): TestTab {
  const segments = path.split(/[\\/]/);
  return {
    id,
    path,
    fileName: segments[segments.length - 1] || path,
    page,
  };
}

function stateWith(tabs: TestTab[], activeId: string | null): PaperTabState<TestTab> {
  return { tabs, activeId };
}

const TAB_A = tab("a", "C:\\Papers\\Alpha.pdf");
const TAB_B = tab("b", "C:\\Papers\\Beta.pdf");
const TAB_C = tab("c", "C:\\Papers\\Gamma.pdf");

describe("normalizePathKey", () => {
  it("trims, unifies separators, collapses duplicates and lowercases", () => {
    expect(normalizePathKey("  C:\\Users\\Alice\\Paper.pdf  ")).toBe(
      "c:/users/alice/paper.pdf",
    );
    expect(normalizePathKey("C:/Users//Alice///Paper.pdf")).toBe(
      "c:/users/alice/paper.pdf",
    );
    expect(normalizePathKey("C:\\Users/Alice\\Paper.pdf")).toBe(
      "c:/users/alice/paper.pdf",
    );
  });

  it("strips a trailing separator except for roots", () => {
    expect(normalizePathKey("C:\\Users\\Alice\\Paper.pdf\\")).toBe(
      "c:/users/alice/paper.pdf",
    );
    expect(normalizePathKey("/papers/Paper.pdf//")).toBe("/papers/paper.pdf");
    expect(normalizePathKey("/")).toBe("/");
    expect(normalizePathKey("C:\\")).toBe("c:/");
    expect(normalizePathKey("C:\\\\")).toBe("c:/");
  });

  it("returns an empty key for whitespace-only input", () => {
    expect(normalizePathKey("   ")).toBe("");
  });
});

describe("findTabByPath", () => {
  it("matches ignoring case and separator differences", () => {
    const state = stateWith([TAB_A, TAB_B], "a");
    expect(findTabByPath(state, "c:/papers/alpha.pdf")).toEqual(TAB_A);
    expect(findTabByPath(state, "C:\\PAPERS\\beta.pdf")).toEqual(TAB_B);
  });

  it("returns undefined when no tab matches", () => {
    const state = stateWith([TAB_A], "a");
    expect(findTabByPath(state, "C:\\Papers\\Missing.pdf")).toBeUndefined();
  });
});

describe("addOrActivateTab", () => {
  it("appends at the right end and activates the new tab", () => {
    const empty: PaperTabState<TestTab> = { tabs: [], activeId: null };
    const first = addOrActivateTab(empty, TAB_A);
    expect(first.outcome).toBe("added");
    expect(first.tab).toBe(TAB_A);
    expect(first.state).toEqual({ tabs: [TAB_A], activeId: "a" });

    const second = addOrActivateTab(first.state, TAB_B);
    expect(second.outcome).toBe("added");
    expect(second.state).toEqual({ tabs: [TAB_A, TAB_B], activeId: "b" });
    expect(first.state.tabs).toEqual([TAB_A]);
  });

  it("activates an existing tab on duplicate path regardless of case and slashes", () => {
    const state = stateWith([TAB_A, TAB_B], "b");
    const duplicate = tab("d", "c:/papers//ALPHA.pdf");

    const result = addOrActivateTab(state, duplicate);

    expect(result.outcome).toBe("activated");
    expect(result.tab).toBe(TAB_A);
    expect(result.state.tabs).toEqual([TAB_A, TAB_B]);
    expect(result.state.tabs).toHaveLength(2);
    expect(result.state.activeId).toBe("a");
    expect(state.activeId).toBe("b");
  });
});

describe("activateTab", () => {
  it("changes the active tab when the id exists", () => {
    const state = stateWith([TAB_A, TAB_B], "b");
    const next = activateTab(state, "a");
    expect(next).toEqual({ tabs: [TAB_A, TAB_B], activeId: "a" });
    expect(state.activeId).toBe("b");
  });

  it("leaves state unchanged for an unknown id", () => {
    const state = stateWith([TAB_A, TAB_B], "b");
    expect(activateTab(state, "missing")).toBe(state);
  });
});

describe("updateTab", () => {
  it("replaces only the target tab immutably", () => {
    const state = stateWith([TAB_A, TAB_B], "b");
    const next = updateTab(state, "a", (current) => ({ ...current, page: 5 }));

    expect(next.activeId).toBe("b");
    expect(next.tabs[0]).toEqual({ ...TAB_A, page: 5 });
    expect(next.tabs[1]).toBe(TAB_B);
    expect(state.tabs[0].page).toBe(1);
    expect(next).not.toBe(state);
    expect(next.tabs).not.toBe(state.tabs);
  });

  it("leaves state unchanged for an unknown id", () => {
    const state = stateWith([TAB_A], "a");
    const updater = vi.fn((current: TestTab) => current);
    expect(updateTab(state, "missing", updater)).toBe(state);
    expect(updater).not.toHaveBeenCalled();
  });
});

describe("closeTab", () => {
  it("activates the right neighbour when closing the active tab", () => {
    const state = stateWith([TAB_A, TAB_B, TAB_C], "b");
    const next = closeTab(state, "b");
    expect(next).toEqual({ tabs: [TAB_A, TAB_C], activeId: "c" });
    expect(state.tabs).toHaveLength(3);
  });

  it("falls back to the left neighbour when closing the active rightmost tab", () => {
    const state = stateWith([TAB_A, TAB_B, TAB_C], "c");
    const next = closeTab(state, "c");
    expect(next).toEqual({ tabs: [TAB_A, TAB_B], activeId: "b" });
  });

  it("activates the right neighbour when closing the active leftmost tab", () => {
    const state = stateWith([TAB_A, TAB_B], "a");
    const next = closeTab(state, "a");
    expect(next).toEqual({ tabs: [TAB_B], activeId: "b" });
  });

  it("preserves the active tab when closing an inactive tab", () => {
    const state = stateWith([TAB_A, TAB_B, TAB_C], "c");
    const next = closeTab(state, "a");
    expect(next).toEqual({ tabs: [TAB_B, TAB_C], activeId: "c" });
  });

  it("empties the state when closing the last tab", () => {
    const state = stateWith([TAB_A], "a");
    expect(closeTab(state, "a")).toEqual({ tabs: [], activeId: null });
  });

  it("leaves state unchanged for an unknown id", () => {
    const state = stateWith([TAB_A, TAB_B], "a");
    expect(closeTab(state, "missing")).toBe(state);
  });
});
