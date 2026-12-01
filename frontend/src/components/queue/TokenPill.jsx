const TokenPill = ({ token, highlight = false, size = 'md' }) => {
  if (!token) return <span className="text-muted">—</span>;
  const sizes = size === 'lg' ? 'px-4 py-2 text-lg' : 'px-3 py-1 text-xs';
  return (
    <span
      className={`inline-flex items-center rounded-xl font-mono font-bold tracking-tight whitespace-nowrap ${sizes} ${
        highlight ? 'bg-lime text-forest-dark' : 'bg-forest text-lime'
      }`}
    >
      {token}
    </span>
  );
};

export default TokenPill;
