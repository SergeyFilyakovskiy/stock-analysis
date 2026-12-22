import { useEffect, useRef } from "react";
import { useAuth } from "./auth-context";
import { API_BASE } from "./queryClient";
import { useToast } from "@/hooks/use-toast";

/**
 * Subscribes to notification-service WebSocket (/ws/{user_id}) and surfaces
 * price alerts, published reports and forecast results as toasts.
 * Reconnects with exponential backoff while the session is alive.
 */
export function useNotifications() {
  const { user, isAuthenticated } = useAuth();
  const { toast } = useToast();
  const toastRef = useRef(toast);
  toastRef.current = toast;
  const userId = user?.id;

  useEffect(() => {
    if (!isAuthenticated || !userId) return;
    let ws: WebSocket | null = null;
    let closed = false;
    let retry = 0;
    let timer: number | undefined;

    const connect = () => {
      if (closed) return;
      const url = `${API_BASE.replace(/^http/, "ws")}/ws/${userId}`;
      ws = new WebSocket(url);
      ws.onopen = () => {
        retry = 0;
      };
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          const d = msg.data ?? {};
          if (msg.type === "forecast_completed") {
            const failed = d.status === "FAILED";
            toastRef.current({
              title: failed ? `Forecast failed: ${d.ticker}` : `Forecast ready: ${d.ticker}`,
              description: failed ? d.error ?? "See the Forecast page for details." : "Open the Forecast page to see the result.",
              variant: failed ? "destructive" : "default",
            });
          } else if (msg.type === "price_alert") {
            toastRef.current({
              title: `Price alert: ${d.ticker}`,
              description: `${d.condition} ${d.target_price} — current ${d.current_price}`,
            });
          } else if (msg.type === "report_published") {
            toastRef.current({
              title: `Report published: ${d.ticker}`,
              description: [d.period, d.fiscal_year].filter(Boolean).join(" "),
            });
          }
        } catch {
          /* ignore malformed frames */
        }
      };
      ws.onclose = () => {
        if (closed) return;
        retry += 1;
        timer = window.setTimeout(connect, Math.min(30_000, 1000 * 2 ** retry));
      };
      ws.onerror = () => ws?.close();
    };

    connect();
    return () => {
      closed = true;
      if (timer !== undefined) clearTimeout(timer);
      ws?.close();
    };
  }, [isAuthenticated, userId]);
}
