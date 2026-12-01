const PageHeader = ({ title, subtitle, children }) => (
  <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
    <div className="min-w-0">
      <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-muted sm:text-base">{subtitle}</p>}
    </div>
    {children && <div className="flex flex-wrap items-center gap-2.5">{children}</div>}
  </div>
);

export default PageHeader;
