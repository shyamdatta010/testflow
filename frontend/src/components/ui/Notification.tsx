import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";
import { cn } from "./cn";

export type NotificationTone = "info" | "pass" | "warn" | "fail";

export interface NotificationItem {
  id: string;
  title: string;
  description?: string;
  tone: NotificationTone;
}

interface NotificationContextValue {
  notify: (item: Omit<NotificationItem, "id">) => void;
  dismiss: (id: string) => void;
}

const NotificationContext = createContext<NotificationContextValue | null>(null);

function ToastIcon({ tone }: { tone: NotificationTone }) {
  if (tone === "pass") {
    return <CheckCircle2 className="h-4 w-4 shrink-0 text-status-pass" aria-hidden="true" />;
  }
  if (tone === "warn") {
    return <AlertTriangle className="h-4 w-4 shrink-0 text-status-warn" aria-hidden="true" />;
  }
  if (tone === "fail") {
    return <XCircle className="h-4 w-4 shrink-0 text-status-fail" aria-hidden="true" />;
  }
  return <Info className="h-4 w-4 shrink-0 text-chart-hover" aria-hidden="true" />;
}

export function NotificationProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const timersRef = useRef<Map<string, number>>(new Map());

  const dismiss = useCallback((id: string) => {
    const timerId = timersRef.current.get(id);
    if (timerId !== undefined) {
      window.clearTimeout(timerId);
      timersRef.current.delete(id);
    }
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const notify = useCallback(
    (item: Omit<NotificationItem, "id">) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev.slice(-3), { ...item, id }]);
      const timerId = window.setTimeout(() => {
        dismiss(id);
      }, 4500);
      timersRef.current.set(id, timerId);
    },
    [dismiss],
  );

  useEffect(() => {
    const timers = timersRef.current;
    return () => {
      timers.forEach((timerId) => window.clearTimeout(timerId));
      timers.clear();
    };
  }, []);

  return (
    <NotificationContext.Provider value={{ notify, dismiss }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2"
      >
        {items.map((item) => {
          const isError = item.tone === "fail";
          return (
            <div
              key={item.id}
              role={isError ? "alert" : "status"}
              aria-live={isError ? "assertive" : "polite"}
              className={cn(
                "tf-overlay-shadow pointer-events-auto flex items-start gap-2.5 rounded-md border border-border bg-surface px-3 py-2.5",
                isError && "border-status-fail/45",
              )}
            >
              <ToastIcon tone={item.tone} />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium text-text tf-wrap">{item.title}</p>
                {item.description && (
                  <p className="mt-0.5 text-[11px] text-text-secondary tf-wrap">
                    {item.description}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                aria-label="Dismiss notification"
                className="rounded p-0.5 text-text-secondary hover:bg-surface-active hover:text-text"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </NotificationContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useNotification(): NotificationContextValue {
  const ctx = useContext(NotificationContext);
  if (!ctx) {
    throw new Error("useNotification must be used inside NotificationProvider");
  }
  return ctx;
}
