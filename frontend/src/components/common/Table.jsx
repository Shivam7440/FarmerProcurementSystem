const Table = ({ columns = [], children, className = '' }) => {
  return (
    <div className={`w-full overflow-x-auto ${className}`}>
      <table className="w-full border-collapse text-left text-sm sm:text-base">
        {columns.length > 0 && (
          <thead>
            <tr className="border-b border-border bg-cream/70 text-xs font-bold uppercase tracking-wider text-muted">
              {columns.map((col) => (
                <th key={col.key || col.label} className={`px-4 py-3 whitespace-nowrap ${col.className || ''}`}>
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody className="divide-y divide-border bg-surface">{children}</tbody>
      </table>
    </div>
  );
};

export default Table;
