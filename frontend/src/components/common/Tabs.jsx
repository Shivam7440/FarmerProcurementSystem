const Tabs = ({ tabs = [], activeTab, onChange, className = '' }) => {
  return (
    <div
      role="tablist"
      className={`inline-flex flex-wrap items-center gap-1.5 rounded-2xl border border-border bg-surface p-1.5 ${className}`}
    >
      {tabs.map((tab) => {
        const isActive = tab.value === activeTab;
        return (
          <button
            key={tab.value}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.value)}
            className={`min-h-9 rounded-xl px-4 py-1.5 text-sm font-semibold transition-colors cursor-pointer ${
              isActive
                ? 'bg-forest text-white'
                : 'text-muted hover:bg-cream hover:text-ink'
            }`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
};

export default Tabs;
