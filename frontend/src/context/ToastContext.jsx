import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

const VARIANT_STYLES = {
  success: 'bg-forest text-white border-forest-dark',
  danger: 'bg-red-700 text-white border-red-800',
  info: 'bg-forest-dark text-white border-forest',
  warning: 'bg-amber-600 text-white border-amber-700',
};

const VARIANT_ICONS = {
  success: CheckCircle2,
  danger: AlertCircle,
  info: Info,
  warning: AlertTriangle,
};

export const ToastProvider = ({ children }) => {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((item) => item.id !== id));
  }, []);

  const push = useCallback(
    (message, variant = 'success', duration = 4500) => {
      const id = Date.now() + Math.random();
      setToasts((current) => [...current, { id, message, variant }]);
      setTimeout(() => dismiss(id), duration);
    },
    [dismiss],
  );

  const value = useMemo(
    () => ({
      success: (message) => push(message, 'success'),
      error: (message) => push(message, 'danger'),
      info: (message) => push(message, 'info'),
      warning: (message) => push(message, 'warning'),
      dismiss,
    }),
    [push, dismiss],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="no-print fixed bottom-4 right-4 z-50 flex max-w-sm flex-col gap-2"
      >
        {toasts.map((toast) => {
          const Icon = VARIANT_ICONS[toast.variant] || Info;
          return (
            <div
              key={toast.id}
              role="alert"
              className={`flex items-start gap-3 rounded-2xl border px-4 py-3 shadow-lg transition-all ${VARIANT_STYLES[toast.variant] || VARIANT_STYLES.info}`}
            >
              <Icon className="mt-0.5 h-5 w-5 shrink-0 text-lime" />
              <div className="flex-1 text-sm font-medium">{toast.message}</div>
              <button
                type="button"
                onClick={() => dismiss(toast.id)}
                className="rounded-lg p-1 text-white/80 hover:bg-white/10 hover:text-white"
                aria-label="Close notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
};

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used inside a <ToastProvider>.');
  }
  return context;
};
