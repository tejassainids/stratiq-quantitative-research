"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

function toWsUrl(apiUrl: string): string {
  const url = new URL(apiUrl.replace(/\/api\/v1$/, ""));
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/api/v1/live-market/ws";
  return url.toString();
}

export type LiveFeedStatus =
  | "connecting"
  | "connected"
  | "disconnected"
  | "stale"
  | "market_closed";

export interface LiveTick {
  symbol: string;
  exchange: string;
  token: string;
  last_traded_price: number;
  exchange_timestamp_iso?: string;
  received_at: string;
  subscription_mode: string;
}

export interface UseLiveMarketReturn {
  status: LiveFeedStatus;
  prices: Record<string, { price: number; updatedAt: string }>;
  subscribedSymbols: string[];
  error: string | null;
  connect: () => void;
  disconnect: () => void;
  subscribe: (symbols: string[]) => void;
  unsubscribe: (symbols: string[]) => void;
}

const STALE_THRESHOLD_MS = 60 * 1000; // 1 minute without a tick = stale

export function useLiveMarket(
  autoSymbols: string[] = []
): UseLiveMarketReturn {
  const [status, setStatus] = useState<LiveFeedStatus>("disconnected");
  const [prices, setPrices] = useState<Record<string, { price: number; updatedAt: string }>>({});
  const [subscribedSymbols, setSubscribedSymbols] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const heartbeatRef = useRef<NodeJS.Timeout | null>(null);
  const lastTickTimeRef = useRef<number>(0);
  const staleCheckRef = useRef<NodeJS.Timeout | null>(null);
  const subscribedRef = useRef<Set<string>>(new Set());

  // Check backend status for market closed condition
  // Returns 'market_closed' if backend reports NSE is closed, 'connected' if streaming, null otherwise
  const checkBackendStatus = async () => {
    try {
      const response = await fetch(`${API_URL}/live-market/status`, { cache: "no-store" });
      if (!response.ok) {
        return null;
      }
      const data = await response.json();
      if (data.connected === false && data.note && data.note.includes("NSE is closed")) {
        return "market_closed";
      }
      if (data.connected === true) {
        return "connected";
      }
    } catch {
      // ignored
    }
    return null;
  };

  const clearReconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  }, []);

  const clearHeartbeat = useCallback(() => {
    if (heartbeatRef.current) {
      clearInterval(heartbeatRef.current);
      heartbeatRef.current = null;
    }
  }, []);

  const clearStaleCheck = useCallback(() => {
    if (staleCheckRef.current) {
      clearInterval(staleCheckRef.current);
      staleCheckRef.current = null;
    }
  }, []);

  const connect = useCallback(() => {
    const wsUrl = toWsUrl(API_URL);
    const ws = new WebSocket(wsUrl);

    wsRef.current = ws;
    setStatus("connecting");
    setError(null);

    ws.onopen = () => {
      clearReconnect();
      setStatus("connected");
      setError(null);
      lastTickTimeRef.current = Date.now();

      // Start heartbeat ping every 30 seconds.
      heartbeatRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ action: "ping" }));
        }
      }, 30000);

      // Periodic staleness check.
      staleCheckRef.current = setInterval(() => {
        if (status === "connected" && lastTickTimeRef.current > 0) {
          const idle = Date.now() - lastTickTimeRef.current;
          if (idle > STALE_THRESHOLD_MS && subscribedRef.current.size > 0) {
            setStatus("stale");
          }
        }
      }, 10000);

      // Subscribe to any symbols already requested.
      if (subscribedRef.current.size > 0) {
        ws.send(
          JSON.stringify({
            action: "subscribe",
            symbols: Array.from(subscribedRef.current),
          })
        );
      } else if (autoSymbols.length > 0) {
        ws.send(
          JSON.stringify({
            action: "subscribe",
            symbols: autoSymbols,
          })
        );
      }
    };

    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);

        if (message.type === "tick") {
          lastTickTimeRef.current = Date.now();
          setStatus("connected");
          setError(null);

          setPrices((prev) => ({
            ...prev,
            [message.symbol]: {
              price: message.last_traded_price,
              updatedAt:
                message.exchange_timestamp_iso || message.received_at,
            },
          }));
          setSubscribedSymbols((prev) => {
            const next = new Set(prev);
            next.add(message.symbol);
            return Array.from(next);
          });
        } else if (message.type === "status") {
          setStatus(message.connected ? "connected" : "disconnected");
          setSubscribedSymbols(message.subscribed_symbols || []);
          subscribedRef.current = new Set(message.subscribed_symbols || []);
        } else if (message.type === "error") {
          setError(message.message);
        }
      } catch {
        // Ignore malformed messages.
      }
    };

    ws.onerror = () => {
      setError("WebSocket connection error.");
      setStatus("disconnected");
    };

    ws.onclose = () => {
      wsRef.current = null;
      clearHeartbeat();
      clearStaleCheck();
      setStatus("disconnected");

      // Auto-reconnect after 5 seconds.
      reconnectTimeoutRef.current = setTimeout(() => {
        connect();
      }, 5000);
    };
  }, [API_URL, autoSymbols, clearReconnect, clearHeartbeat, clearStaleCheck, status]);

  const disconnect = useCallback(() => {
    clearReconnect();
    clearHeartbeat();
    clearStaleCheck();
    const ws = wsRef.current;
    if (ws) {
      ws.close();
      wsRef.current = null;
    }
    setStatus("disconnected");
    setPrices({});
    setSubscribedSymbols([]);
    subscribedRef.current = new Set();
    lastTickTimeRef.current = 0;
  }, [clearReconnect, clearHeartbeat, clearStaleCheck]);

  const subscribe = useCallback(
    (symbols: string[]) => {
      symbols.forEach((s) => subscribedRef.current.add(s));
      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            action: "subscribe",
            symbols,
          })
        );
      }
    },
    []
  );

  const unsubscribe = useCallback(
    (symbols: string[]) => {
      symbols.forEach((s) => subscribedRef.current.delete(s));
      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            action: "unsubscribe",
            symbols,
          })
        );
      }
    },
    []
  );

  // Connect on mount, disconnect on unmount.
  useEffect(() => {
    connect();
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  // Periodically check backend status to detect market closed condition
  useEffect(() => {
    let mounted = true;

    const check = async () => {
      const backendStatus = await checkBackendStatus();
      if (!mounted) return;

      // If backend says market is closed, show market_closed
      // Don't override if WebSocket already has a more specific state
      if (backendStatus === "market_closed" && status !== "connected") {
        setStatus("market_closed");
      } else if (backendStatus === "connected" && status === "market_closed") {
        // Market just came back, reset to disconnected so reconnect can happen
        setStatus("disconnected");
      }
    };

    check();

    const interval = setInterval(check, 10000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, [checkBackendStatus, status]);

  return {
    status,
    prices,
    subscribedSymbols,
    error,
    connect,
    disconnect,
    subscribe,
    unsubscribe,
  };
}