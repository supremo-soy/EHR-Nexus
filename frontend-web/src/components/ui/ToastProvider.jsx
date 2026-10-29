import { createContext, useContext, useState, useCallback, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) throw new Error('useToast must be used within ToastProvider');
  return context;
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const timers = useRef(new Map());
  useEffect(() => { const pending=timers.current; return () => { for (const timer of pending.values()) clearTimeout(timer); pending.clear(); }; }, []);

  const addToast = useCallback((message, type = 'success') => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);

    // Failed changes remain available until dismissed; never hide recovery text.
    if (type !== 'error') timers.current.set(id, setTimeout(() => {
      timers.current.delete(id); setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 6000));
  }, []);

  const removeToast = (id) => {
    clearTimeout(timers.current.get(id)); timers.current.delete(id);
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      {createPortal(<div data-live-region="true" className="sr-only"><div role="status" aria-live="polite" aria-atomic="true">{toasts.filter(t=>t.type!=='error').map(t=>t.message).join('. ')}</div><div role="alert" aria-atomic="true">{toasts.filter(t=>t.type==='error').map(t=>t.message).join('. ')}</div></div>,document.body)}
      <div className="fixed top-3 right-3 z-[60] flex max-h-[calc(100dvh-1.5rem)] w-[calc(100%-1.5rem)] max-w-sm flex-col gap-2 overflow-y-auto overscroll-contain">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            onFocusCapture={() => {clearTimeout(timers.current.get(toast.id)); timers.current.delete(toast.id);}}
            onMouseEnter={() => {clearTimeout(timers.current.get(toast.id)); timers.current.delete(toast.id);}}
            className="animate-in slide-in-from-top-8 fade-in duration-300 flex items-center gap-3 bg-white border border-slate-200 shadow-lg px-4 py-3 rounded-xl dark:bg-slate-800 dark:border-slate-600"
          >
            {toast.type === 'success' && <CheckCircle2 className="text-success" size={20} />}
            {toast.type === 'error' && <AlertCircle className="text-danger" size={20} />}
            {toast.type === 'info' && <Info className="text-primary" size={20} />}

            <span className="min-w-0 break-words text-sm font-medium text-slate-800 flex-1 dark:text-slate-100">{toast.message}</span>

            <button aria-label="Dismiss notification" onClick={() => removeToast(toast.id)} className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-lg text-slate-600 hover:text-slate-900 dark:text-slate-300 transition-colors">
              <X size={16} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
