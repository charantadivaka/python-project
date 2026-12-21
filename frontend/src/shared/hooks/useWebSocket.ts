import { useEffect, useRef, useState } from "react";

export type WsConnectionState = "connecting" | "open" | "closed";

interface UseWebSocketOptions<TMessage> {
  path: string | null;
  enabled?: boolean;
  onMessage?: (message: TMessage) => void;
  onOpen?: (isReconnect: boolean) => void;
}

export function buildWebSocketUrl(path: string): string {
  const configuredBase = import.meta.env.VITE_WS_BASE_URL ?? "/ws";
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  if (
    configuredBase.startsWith("ws://") ||
    configuredBase.startsWith("wss://")
  ) {
    return `${configuredBase.replace(/\/$/, "")}${normalizedPath}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const basePath = configuredBase.startsWith("/")
    ? configuredBase
    : `/${configuredBase}`;
  return `${protocol}//${window.location.host}${basePath.replace(/\/$/, "")}${normalizedPath}`;
}

export function useWebSocket<TMessage = unknown>({
  path,
  enabled = true,
  onMessage,
  onOpen,
}: UseWebSocketOptions<TMessage>): WsConnectionState {
  const [state, setState] = useState<WsConnectionState>("closed");
  const onMessageRef = useRef(onMessage);
  const onOpenRef = useRef(onOpen);

  useEffect(() => {
    onMessageRef.current = onMessage;
    onOpenRef.current = onOpen;
  }, [onMessage, onOpen]);

  useEffect(() => {
    if (!enabled || !path) {
      setState("closed");
      return;
    }

    let disposed = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let attempt = 0;
    let hasConnectedOnce = false;

    const clearTimers = () => {
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (pingTimer !== null) {
        window.clearInterval(pingTimer);
        pingTimer = null;
      }
    };

    const connect = () => {
      if (disposed) return;
      setState("connecting");

      const url = buildWebSocketUrl(path);
      socket = new WebSocket(url);

      socket.onopen = () => {
        if (disposed) return;
        const isReconnect = hasConnectedOnce;
        hasConnectedOnce = true;
        attempt = 0;
        setState("open");
        onOpenRef.current?.(isReconnect);
        pingTimer = window.setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "ping" }));
          }
        }, 25_000);
      };

      socket.onmessage = (event) => {
        if (disposed) return;
        try {
          const parsed = JSON.parse(event.data) as TMessage;
          onMessageRef.current?.(parsed);
        } catch {
          // Ignore malformed non-JSON frames
        }
      };

      socket.onclose = (event) => {
        clearTimers();
        if (disposed) return;
        setState("closed");

        // Do not retry terminal auth or not-found close codes
        if ([4401, 4403, 4404].includes(event.code)) {
          return;
        }
        const delayMs = Math.min(15_000, 1000 * 2 ** attempt);
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delayMs);
      };
    };

    connect();

    return () => {
      disposed = true;
      clearTimers();
      if (socket && socket.readyState <= WebSocket.OPEN) {
        socket.close();
      }
    };
  }, [path, enabled]);

  return state;
}
