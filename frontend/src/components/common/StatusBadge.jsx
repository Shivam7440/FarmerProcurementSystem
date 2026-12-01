import { humanizeStatus } from '../../utils/formatters';

const STATUS_CLASSES = {
  confirmed: 'bg-sky-100 text-sky-900 border-sky-200',
  waiting: 'bg-amber-100 text-amber-900 border-amber-200',
  called: 'bg-lime text-forest-dark border-lime-soft font-bold',
  serving: 'bg-forest text-lime border-forest-dark font-bold',
  completed: 'bg-emerald-100 text-emerald-900 border-emerald-200',
  cancelled: 'bg-stone-200 text-stone-800 border-stone-300',
  no_show: 'bg-red-100 text-red-900 border-red-200',
  pending: 'bg-amber-100 text-amber-900 border-amber-200',
  partial: 'bg-sky-100 text-sky-900 border-sky-200',
  paid: 'bg-emerald-100 text-emerald-900 border-emerald-200',
  active: 'bg-emerald-100 text-emerald-900 border-emerald-200',
  inactive: 'bg-stone-200 text-stone-800 border-stone-300',
  full: 'bg-red-100 text-red-900 border-red-200',
};

export const Badge = ({ children, tone = 'neutral', className = '' }) => {
  const tones = {
    neutral: 'bg-cream text-ink border-border',
    forest: 'bg-forest text-white border-forest-dark',
    lime: 'bg-lime text-forest-dark border-lime-soft',
    success: 'bg-emerald-100 text-emerald-900 border-emerald-200',
    warning: 'bg-amber-100 text-amber-900 border-amber-200',
    danger: 'bg-red-100 text-red-900 border-red-200',
    info: 'bg-sky-100 text-sky-900 border-sky-200',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${tones[tone] || tones.neutral} ${className}`}
    >
      {children}
    </span>
  );
};

const StatusBadge = ({ status, className = '' }) => {
  if (!status) {
    return <Badge className={className}>—</Badge>;
  }
  const key = String(status).toLowerCase();
  const style = STATUS_CLASSES[key] || 'bg-cream text-ink border-border';
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${style} ${className}`}
    >
      {humanizeStatus(status)}
    </span>
  );
};

export default StatusBadge;
