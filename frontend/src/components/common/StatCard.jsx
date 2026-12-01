const StatCard = ({ icon: IconComponent, label, value, subtext, highlight = false }) => {
  return (
    <div
      className={`rounded-2xl border p-5 transition-colors ${
        highlight
          ? 'border-forest-dark bg-forest text-white'
          : 'border-border bg-surface text-ink'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className={`text-sm font-medium ${highlight ? 'text-white/80' : 'text-muted'}`}>
            {label}
          </div>
          <div className="mt-1.5 text-2xl font-bold tracking-tight">{value}</div>
          {subtext && (
            <div className={`mt-1 text-xs font-medium ${highlight ? 'text-lime' : 'text-muted'}`}>
              {subtext}
            </div>
          )}
        </div>
        {typeof IconComponent === 'function' && (
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${
              highlight ? 'bg-lime text-forest-dark' : 'bg-cream text-forest'
            }`}
          >
            <IconComponent className="h-5 w-5" aria-hidden="true" />
          </div>
        )}
      </div>
    </div>
  );
};

export default StatCard;
