import { useEffect, useState } from 'react';
import { WifiOff } from 'lucide-react';

const OfflineBanner = () => {
  const [isOffline, setIsOffline] = useState(!navigator.onLine);

  useEffect(() => {
    const goOffline = () => setIsOffline(true);
    const goOnline = () => setIsOffline(false);
    window.addEventListener('offline', goOffline);
    window.addEventListener('online', goOnline);
    return () => {
      window.removeEventListener('offline', goOffline);
      window.removeEventListener('online', goOnline);
    };
  }, []);

  if (!isOffline) return null;

  return (
    <div
      role="status"
      className="no-print flex items-center justify-center gap-2 bg-amber-500 px-4 py-2 text-sm font-semibold text-ink"
    >
      <WifiOff className="h-4 w-4" />
      You are currently offline. Live queue updates will resume when reconnected.
    </div>
  );
};

export default OfflineBanner;
