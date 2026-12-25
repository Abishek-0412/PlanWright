/** A row of tabs. Arrow keys move the selection, and only the selected tab is a Tab stop. */
export function TabList<Tab extends string>({
  label,
  tabs,
  selected,
  onSelect,
}: {
  label: string;
  tabs: readonly Tab[];
  selected: Tab;
  onSelect: (tab: Tab) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className="flex overflow-x-auto border-b border-line px-4"
      onKeyDown={(event) => {
        const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (step === 0) return;
        const next = (tabs.indexOf(selected) + step + tabs.length) % tabs.length;
        onSelect(tabs[next]);
        (event.currentTarget.children[next] as HTMLElement).focus();
      }}
    >
      {tabs.map((tab) => (
        <button
          key={tab}
          type="button"
          role="tab"
          aria-selected={tab === selected}
          tabIndex={tab === selected ? 0 : -1}
          onClick={() => onSelect(tab)}
          className="h-11.5 border-b-2 border-transparent px-3 text-sm font-semibold whitespace-nowrap text-quiet transition-colors -outline-offset-2 hover:text-ink aria-selected:border-accent aria-selected:text-ink"
        >
          {tab}
        </button>
      ))}
    </div>
  );
}
