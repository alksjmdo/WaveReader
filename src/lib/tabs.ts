export interface PaperTabBase {
  id: string;
  path: string;
  fileName: string;
}

export interface PaperTabState<T extends PaperTabBase> {
  tabs: T[];
  activeId: string | null;
}

export type AddOrActivateOutcome = "added" | "activated";

export interface AddOrActivateResult<T extends PaperTabBase> {
  state: PaperTabState<T>;
  tab: T;
  outcome: AddOrActivateOutcome;
}

/**
 * Normalised key for duplicate detection: trim, unify separators to `/`,
 * collapse repeated separators, drop a trailing separator (except a root),
 * and lowercase. v1.3 targets Windows, so paths compare case-insensitively.
 */
export function normalizePathKey(path: string): string {
  let key = path.trim().replace(/\\/g, "/").replace(/\/+/g, "/").toLowerCase();
  if (key.length > 1 && key.endsWith("/") && !/^[a-z]:\/$/.test(key)) {
    key = key.slice(0, -1);
  }
  return key;
}

export function findTabByPath<T extends PaperTabBase>(
  state: PaperTabState<T>,
  path: string,
): T | undefined {
  const key = normalizePathKey(path);
  return state.tabs.find((tab) => normalizePathKey(tab.path) === key);
}

export function addOrActivateTab<T extends PaperTabBase>(
  state: PaperTabState<T>,
  tab: T,
): AddOrActivateResult<T> {
  const existing = findTabByPath(state, tab.path);
  if (existing) {
    return {
      state: { ...state, activeId: existing.id },
      tab: existing,
      outcome: "activated",
    };
  }
  return {
    state: { tabs: [...state.tabs, tab], activeId: tab.id },
    tab,
    outcome: "added",
  };
}

export function activateTab<T extends PaperTabBase>(
  state: PaperTabState<T>,
  id: string,
): PaperTabState<T> {
  if (!state.tabs.some((tab) => tab.id === id)) return state;
  if (state.activeId === id) return state;
  return { ...state, activeId: id };
}

export function updateTab<T extends PaperTabBase>(
  state: PaperTabState<T>,
  id: string,
  updater: (tab: T) => T,
): PaperTabState<T> {
  if (!state.tabs.some((tab) => tab.id === id)) return state;
  return {
    ...state,
    tabs: state.tabs.map((tab) => (tab.id === id ? updater(tab) : tab)),
  };
}

export function closeTab<T extends PaperTabBase>(
  state: PaperTabState<T>,
  id: string,
): PaperTabState<T> {
  const index = state.tabs.findIndex((tab) => tab.id === id);
  if (index === -1) return state;
  const tabs = state.tabs.filter((tab) => tab.id !== id);
  if (tabs.length === 0) return { tabs: [], activeId: null };
  if (id !== state.activeId) return { tabs, activeId: state.activeId };
  const rightNeighbour = state.tabs[index + 1];
  const leftNeighbour = state.tabs[index - 1];
  return { tabs, activeId: (rightNeighbour ?? leftNeighbour).id };
}
