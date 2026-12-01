export const Card = ({ children, className = '', dark = false }) => (
  <div
    className={`rounded-2xl border transition-colors ${
      dark
        ? 'border-forest-dark bg-forest text-white'
        : 'border-border bg-surface text-ink'
    } ${className}`}
  >
    {children}
  </div>
);

export const CardHeader = ({ children, className = '' }) => (
  <div className={`flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4 ${className}`}>
    {children}
  </div>
);

export const CardTitle = ({ children, className = '' }) => (
  <h2 className={`text-lg font-bold tracking-tight ${className}`}>{children}</h2>
);

export const CardBody = ({ children, className = '' }) => (
  <div className={`p-5 ${className}`}>{children}</div>
);

export default Card;
