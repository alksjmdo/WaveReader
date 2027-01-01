export interface PaperTabItem {
  id: string;
  fileName: string;
  path: string;
  generating: boolean;
}

interface PaperTabsProps {
  tabs: PaperTabItem[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onClose: (id: string) => void;
  onAdd: () => void;
}

export function PaperTabs({ tabs, activeId, onSelect, onClose, onAdd }: PaperTabsProps) {
  return (
    <div className="tab-bar">
      <div className="tab-list" role="tablist" aria-label="Paper Tab 栏">
        {tabs.map((tab) => {
          const active = tab.id === activeId;
          return (
            <div
              key={tab.id}
              className={
                "tab" + (active ? " active" : "") + (tab.generating ? " generating" : "")
              }
              role="presentation"
            >
              <button
                type="button"
                role="tab"
                aria-selected={active}
                className="tab-select"
                title={tab.path}
                onClick={() => onSelect(tab.id)}
              >
                <span className="tab-name">{tab.fileName}</span>
                {tab.generating && (
                  <span className="tab-generating" title="生成中">
                    生成中…
                  </span>
                )}
              </button>
              <button
                type="button"
                className="tab-close"
                aria-label={`关闭 ${tab.fileName}`}
                title={tab.generating ? "生成中…" : "关闭"}
                disabled={tab.generating}
                onClick={() => onClose(tab.id)}
              >
                ×
              </button>
            </div>
          );
        })}
      </div>
      <button
        type="button"
        className="tab-add"
        aria-label="打开 PDF"
        title="打开 PDF"
        onClick={onAdd}
      >
        +
      </button>
    </div>
  );
}
