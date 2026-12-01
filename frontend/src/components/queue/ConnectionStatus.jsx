import { Wifi, WifiOff, RefreshCw } from 'lucide-react';

const CONFIG = {
  connected: { label: 'Live', classes: 'bg-emerald-100 text-emerald-900 border-emerald-200', dot: 'bg-emerald-600', Icon: Wifi },
  connecting: { label: 'Connecting', classes: 'bg-amber-100 text-amber-900 border-amber-200', dot: 'bg-amber-500 animate-pulse', Icon: RefreshCw },
  disconnected: { label: 'Reconnecting', classes: 'bg-amber-100 text-amber-900 border-amber-200', dot: 'bg-amber-500 animate-pulse', Icon: RefreshCw },
  error: { label: 'Polling / Offline', classes: 'bg-red-100 text-red-900 border-red-200', dot: 'bg-red-600', Icon: WifiOff },
  idle: { label: 'Standby', classes: 'bg-cream text-muted border-border', dot: 'bg-muted', Icon: WifiOff },
};

const ConnectionStatus = ({ status = 'idle' }) => {
  const cfg = CONFIG[status] || CONFIG.idle;
  const Icon = cfg.Icon;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${cfg.classes}`}>
      <span className={`h-2 w-2 rounded-full ${cfg.dot}`} />
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      {cfg.label}
    </span>
  );
};

export default ConnectionStatus;
