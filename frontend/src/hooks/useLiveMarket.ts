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
const EMPTY_SYMBOLS_ARRAY: string[] = [];

export function useLiveMarket(
  autoSymbols: string[] = EMPTY_SYMBOLS_ARRAY
): UseLiveMarketReturn {
  // --- Stable refs for all mutable state ---
  const wsRef = useRef<WebSocket | null>(null);        // current WebSocket instance
  const subscribedRef = useRef<Set<string>>(new Set()); // tracked symbols
  const lastTickTimeRef = useRef<number>(0);          // last tick timestamp
  const reconnectAttemptRef = useRef<number>(0);      // retry count for backoff
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null); // pending reconnect timer
  const heartbeatIdRef = useRef<ReturnType<typeof setInterval> | null>(null); // heartbeat interval
  const staleIdRef = useRef<ReturnType<typeof setInterval> | null>(null); // stale-check interval
  const mountedRef = useRef<boolean>(true);          // mounting lifetime flag (stays true)
  const wasIntentionalDisconnectRef = useRef<boolean>(false); // intentional-disconnect guard
  const statusRef = useRef<LiveFeedStatus>("disconnected"); // status ref (never resets on cleanup)
  const pollingActiveRef = useRef<boolean>(true); // prevents in-flight fetches after cleanup

  // --- Automatic vs manual subscription tracking ---
  const autoSubscribedRef = useRef<Set<string>>(new Set()); // auto-managed symbols
  const manualSubscribedRef = useRef<Set<string>>(new Set()); // user-managed symbols

  // --- Stable helper: updates both ref and React state ---
  const updateStatus = useCallback((nextStatus: LiveFeedStatus) => {
    statusRef.current = nextStatus;
    setStatus(nextStatus);
  }, []);

  // --- React state (derived from refs where possible) ---
  const [status, setStatus] = useState<LiveFeedStatus>("disconnected");
  const [prices, setPrices] = useState<Record<string, { price: number; updatedAt: string }>>({});
  const [error, setError] = useState<string | null>(null);
  const [subscribedSymbols, setSubscribedSymbols] = useState<string[]>([]);

  // --- Fixed backoff sequence: 5s → 10s → 20s → 30s → 30s ---
  const backoffDelays = [5000, 10000, 20000, 30000, 30000];
  const backoffIndexRef = useRef<number>(0); // tracks which delay we're at

  // --- Stable callbacks (no status/autoSymbols in deps) ---
  // Functional updates instead of capturing status in closures

  const clearReconnect = useCallback(() => {
    if (reconnectTimeoutRef.current !== null) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
      // Do NOT reset reconnectAttemptRef here — only reset on successful onopen
    }
  }, []);

  const clearHeartbeat = useCallback(() => {
    if (heartbeatIdRef.current !== null) {
      clearInterval(heartbeatIdRef.current);
      heartbeatIdRef.current = null;
    }
  }, []);

  const clearStaleCheck = useCallback(() => {
    if (staleIdRef.current !== null) {
      clearInterval(staleIdRef.current);
      staleIdRef.current = null;
    }
  }, []);

  // --- Stable connect using refs for mutable state ---
  // No status/autoSymbols in deps — all mutable state read from refs directly
  const connect = useCallback(() => {
    // --- Prevent duplicate connections ---
    // If an existing socket is CONNECTING or OPEN, do not open a new one
    if (wsRef.current?.readyState === WebSocket.CONNECTING || wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    // Cancel any pending reconnect since we're opening a new socket
    if (reconnectTimeoutRef.current !== null) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
      // Do NOT reset reconnectAttemptRef here — only reset on successful onopen
    }

    // Cancel any running intervals from a previous socket
    if (heartbeatIdRef.current !== null) {
      clearInterval(heartbeatIdRef.current);
      heartbeatIdRef.current = null;
    }
    if (staleIdRef.current !== null) {
      clearInterval(staleIdRef.current);
      staleIdRef.current = null;
    }

    const wsUrl = toWsUrl(API_URL);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    wasIntentionalDisconnectRef.current = false; // reset guard on new connection
    // FIX: Store autoSymbols in autoSubscribedRef so they survive reconnects
    autoSymbols.forEach((s) => autoSubscribedRef.current.add(s));
    // Preserve manually subscribed symbols across reconnects
    // manualSubscribedRef is maintained by subscribe/unsubscribe calls

    // Send connecting status to parent immediately
    updateStatus("connecting");
    setError(null);
    lastTickTimeRef.current = Date.now();

    // Start heartbeat ping every 30 seconds.
    heartbeatIdRef.current = setInterval(() => {
      // FIX: Verify socket is still the current one before sending
      if (ws.readyState === WebSocket.OPEN && wsRef.current === ws && mountedRef.current) {
        ws.send(JSON.stringify({ action: "ping" }));
      }
    }, 30000);

    // Periodic staleness check — 1 minute without a tick = stale
    staleIdRef.current = setInterval(() => {
      // FIX: Use statusRef (stable) not captured status
      if (statusRef.current !== "connected") {
        // Socket is not connected, stop stale check
        return;
      }
      if (mountedRef.current && lastTickTimeRef.current > 0) {
        const idle = Date.now() - lastTickTimeRef.current;
        const hasSubscribed = autoSubscribedRef.current.size > 0 || manualSubscribedRef.current.size > 0;
        if (idle > STALE_THRESHOLD_MS && hasSubscribed) {
          updateStatus("stale");
        }
      }
    }, 10000);

    ws.onopen = () => {
      // FIX: Ownership + mounted guard — discard if socket changed or unmounted
      if (wsRef.current !== ws || !mountedRef.current) return;
      clearReconnect();
      updateStatus("connected");
      setError(null);
      // FIX: Reset backoff index only on successful connection
      backoffIndexRef.current = 0;
      // Subscribe to combined auto + manual symbols
      const combined = [...new Set([...autoSubscribedRef.current, ...manualSubscribedRef.current])];
      if (combined.length > 0) {
        ws.send(
          JSON.stringify({
            action: "subscribe",
            symbols: combined,
          })
        );
      }
    };

    ws.onmessage = (event) => {
      // FIX: Verify socket ownership before modifying state
      if (ws.readyState !== WebSocket.OPEN || wsRef.current !== ws) {
        return;
      }
      try {
        const message = JSON.parse(event.data);

        if (message.type === "tick") {
          lastTickTimeRef.current = Date.now();
          updateStatus("connected");
          setError(null);

          setPrices((prev) => ({
            ...prev,
            [message.symbol]: {
              price: message.last_traded_price,
              updatedAt: message.exchange_timestamp_iso || message.received_at,
            },
          }));
          setSubscribedSymbols((prev) => {
            const next = new Set(prev);
            next.add(message.symbol);
            return Array.from(next);
          });
          // Track symbol as manually subscribed (via tick)
          manualSubscribedRef.current.add(message.symbol);
        } else if (message.type === "status") {
          // Update both the ref and React state from backend
          const backendSymbols = message.subscribed_symbols || [];
          // Track as manually subscribed since backend confirmed them
          manualSubscribedRef.current = new Set(backendSymbols);
          setSubscribedSymbols(backendSymbols);
          // Status is set via onclose or message.type === "status" with connected flag
        } else if (message.type === "error") {
          setError(message.message);
        }
      } catch {
        // Ignore malformed messages.
      }
    };

    ws.onerror = () => {
      // FIX: Verify socket ownership
      if (wsRef.current !== ws) {
        return;
      }
      if (mountedRef.current) {
        setError("WebSocket connection error.");
        updateStatus("disconnected");
      }
    };

    ws.onclose = (event) => {
      // FIX: Verify socket ownership before cleanup
      if (wsRef.current !== ws) {
        return;
      }
      wsRef.current = null;
      // Clear intervals only if this socket is still the current one
      if (wsRef.current === null) {
        clearHeartbeat();
        clearStaleCheck();
      }
      // Update status to disconnected before scheduling reconnection
      updateStatus("disconnected");

      // Only auto-reconnect if the component is still mounted
      // and the disconnect was NOT intentional
      if (mountedRef.current && !wasIntentionalDisconnectRef.current) {
        // FIX: Increment retry count, then use fixed sequence
        reconnectAttemptRef.current += 1;
        // Clamp index to available delays: 5s, 10s, 20s, 30s, 30s
        const retryIndex = Math.min(reconnectAttemptRef.current - 1, backoffDelays.length - 1);
        const nextDelay = backoffDelays[retryIndex];
        // FIX: Set timeout ref to null immediately, then schedule
        reconnectTimeoutRef.current = setTimeout(() => {
          // FIX: Clear timeout ref before checking guards
          reconnectTimeoutRef.current = null;
          // FIX: Check mounted and intentional-disconnect guard
          if (mountedRef.current && !wasIntentionalDisconnectRef.current) {
            connect();
          }
        }, nextDelay);
      }
    };
  }, []); // <-- empty deps: all mutable state via refs

  // --- Disconnect: intentional cut, no reconnect after unmount ---
  const disconnect = useCallback(() => {
    wasIntentionalDisconnectRef.current = true;
    clearReconnect();
    clearHeartbeat();
    clearStaleCheck();
    const ws = wsRef.current;
    if (ws) {
      ws.close();
      wsRef.current = null;
    }
    // Note: DO NOT set mountedRef.current = false here.
    // mountedRef represents component mount state, not user intent.
    // Only unmount cleanup should affect reconnection behavior.
    updateStatus("disconnected");
    setPrices({});
    setSubscribedSymbols([]);
    lastTickTimeRef.current = 0;
  }, []);

  // --- subscribe / unsubscribe (no deps needed; read from refs) ---
  const subscribe = useCallback(
    (symbols: string[]) => {
      symbols.forEach((s) => manualSubscribedRef.current.add(s));
      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            action: "subscribe",
            symbols,
          })
        );
      }
      // Also update React state (combined set)
      setSubscribedSymbols([...new Set([...autoSubscribedRef.current, ...manualSubscribedRef.current])]);
    },
    []
  );

  const unsubscribe = useCallback(
    (symbols: string[]) => {
      symbols.forEach((s) => manualSubscribedRef.current.delete(s));
      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            action: "unsubscribe",
            symbols,
          })
        );
      }
      // Also update React state (combined set)
      setSubscribedSymbols([...new Set([...autoSubscribedRef.current, ...manualSubscribedRef.current])]);
    },
    []
  );

  // --- Connect on mount, intentional disconnect on unmount ---
  useEffect(() => {
    mountedRef.current = true;
    connect();
    return () => {
      // MARK Intentional disconnect so auto-reconnect is suppressed on unmount
      wasIntentionalDisconnectRef.current = true;
      // Clean up: disconnect and clear all intervals
      disconnect();
    };
  }, []); // empty deps: connect/disconnect are stable ref-based functions

  // --- Sync autoSymbols with autoSubscribedRef, preserve manual subscriptions ---
  useEffect(() => {
    // Ensure autoSymbols are in autoSubscribedRef (survives reconnects)
    // Only add/remove auto symbols, never touch manual subscriptions
    autoSymbols.forEach((s) => autoSubscribedRef.current.add(s));
    // Remove auto symbols that are no longer in the autoSymbols list
    autoSubscribedRef.current.forEach((s) => {
      if (!autoSymbols.includes(s)) {
        autoSubscribedRef.current.delete(s);
      }
    });
    // Preserve manually added symbols — combined set for socket subscription
    const combined = [...new Set([...autoSubscribedRef.current, ...manualSubscribedRef.current])];
    // If socket is open, send updated subscription
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(
        JSON.stringify({
          action: "subscribe",
          symbols: combined,
        })
      );
    }
  }, [autoSymbols]); // re-run when autoSymbols changes

  // --- Periodically check backend status for market_closed detection ---
  // Standalone effect — completely independent of WebSocket state
  // mountedRef stays true for the entire mounted lifetime
  // only set false during effect cleanup (but we won't do that)
  useEffect(() => {
    // FIX: Strict Mode — set active flag at start
    pollingActiveRef.current = true;
    // FIX: statusRef is stable (never resets on cleanup), so polling won't overwrite
    // a genuinely connected WebSocket state
    const check = async () => {
      if (!pollingActiveRef.current) return;
      try {
        const response = await fetch(`${API_URL}/live-market/status`, { cache: "no-store" });
        if (!pollingActiveRef.current) return;
        if (!response.ok) {
          // Don't set mounted false here accidentally — just return
          return;
        }
        if (!pollingActiveRef.current) return;
        const data = await response.json();
        // FIX: Use statusRef (stable) for comparison, not captured React state
        if (!pollingActiveRef.current) return;
        if (data.connected === false && data.note && data.note.includes("NSE is closed")) {
          if (statusRef.current !== "connected") {
            updateStatus("market_closed");
          }
        } else if (data.connected === true && statusRef.current === "market_closed") {
          // Market just came back — reset to disconnected so reconnect can happen
          updateStatus("disconnected");
        }
      } catch {
        // ignored
      }
    };
    check();
    const interval = setInterval(() => {
      if (!pollingActiveRef.current) return;
      check();
    }, 10000);
    return () => {
      pollingActiveRef.current = false;
      clearInterval(interval);
    };
  }, [API_URL]); // only API_URL changes need a new effect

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