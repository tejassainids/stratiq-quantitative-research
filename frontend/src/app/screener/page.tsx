

"use client";

import { useMemo, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import StockAutocomplete from "../components/stock-autocomplete";
import Brand from "../components/brand";
import { useLiveMarket } from "@/hooks/useLiveMarket";

import {
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  BarChart3,
  CandlestickChart,
  CheckCircle2,
  Database,
  FileText,
  Filter,
  LayoutDashboard,
  Loader2,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  XCircle,
} from "lucide-react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

type TradingStyle = "swing" | "intraday" | "positional";
type DirectionFilter = "all" | "bullish" | "bearish" | "neutral";

interface Candidate {
  symbol: string;
  trading_style: string;
  decision: string;

  context?: {
    analysis_timestamp?: string;
    data_freshness?: string;
    data_freshness_days?: number;
    data_quality?: string;

    ohlcv?: {
      close?: number;
      volume?: number;
      date?: string;
    };

    indicators?: {
      rsi_14?: {
        current?: number;
      };
      atr_14?: {
        current?: number;
      };
    };

    liquidity?: {
      relative_volume?: number;
      average_volume_20?: number;
    };
  };

  trade_idea?: {
    direction?: string;
    recommendation?: string;
    entry_price?: number;
    stop_loss?: number;
    target_1?: number;
    target_2?: number;
    quantity?: number;
    max_loss?: number;
    risk_reward_ratio?: number;
    expected_holding_period?: string;

    risk_validation?: {
      approved?: boolean;
    };
  };

  ranking?: {
    score?: number;
    rank?: number | null;
    eligible?: boolean;
    risk_approved?: boolean;
  };
}

interface ScreenResponse {
  total_scanned: number;
  candidate_count: number;
  rejected_count: number;
  candidates: Candidate[];
  rejected: Candidate[];
  trading_style: string;
  min_score: number;
}

const initialSymbols = "RELIANCE.NS, TCS.NS, INFY.NS";

const navigation = [
  {
    name: "Dashboard",
    href: "/",
    icon: LayoutDashboard,
  },
  {
    name: "Stock Screener",
    href: "/screener",
    icon: Filter,
  },
  {
    name: "Stock Analysis",
    href: "/analysis",
    icon: CandlestickChart,
  },
  {
    name: "Portfolio & Risk",
    href: "/portfolio",
    icon: ShieldCheck,
  },
  {
    name: "Trade Research",
    href: "/research",
    icon: FileText,
  },
  {
    name: "Settings",
    href: "/settings",
    icon: Settings,
  },
];

function formatPrice(value?: number) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

function formatNumber(value?: number, decimals = 2) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }

  return value.toFixed(decimals);
}

function cleanSymbol(symbol: string) {
  return symbol.replace(/\.NS$/i, "");
}

function normalizeSymbols(value: string) {
  return [
    ...new Set(
      value
        .split(/[,\n\s]+/)
        .map((symbol) => symbol.trim().toUpperCase())
        .filter(Boolean)
        .map((symbol) =>
          symbol.endsWith(".NS") ? symbol : `${symbol}.NS`
        )
    ),
  ];
}

export default function ScreenerPage() {
  const [symbols, setSymbols] = useState(initialSymbols);
  const [stockQuery, setStockQuery] = useState("");

  const [tradingStyle, setTradingStyle] =
    useState<TradingStyle>("swing");

  const [directionFilter, setDirectionFilter] =
    useState<DirectionFilter>("all");

  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState("0");

  const [data, setData] = useState<ScreenResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const selectedSymbols = useMemo(
    () => normalizeSymbols(symbols),
    [symbols]
  );

  // Live market data (WebSocket) for selected NSE symbols.
  const liveSymbols = selectedSymbols.map((s) => s.replace(".NS", ""));
  const {
    status: screenerLiveStatus,
    prices: screenerLivePrices,
    error: screenerLiveError,
  } = useLiveMarket(liveSymbols);

  function addStock(symbol: string) {
    const normalized = symbol.toUpperCase().endsWith(".NS")
      ? symbol.toUpperCase()
      : `${symbol.toUpperCase()}.NS`;

    if (selectedSymbols.includes(normalized)) {
      setStockQuery("");
      return;
    }

    setSymbols([...selectedSymbols, normalized].join(", "));
    setStockQuery("");
  }

  function removeStock(symbol: string) {
    setSymbols(
      selectedSymbols
        .filter((item) => item !== symbol)
        .join(", ")
    );
  }

  async function runScreen() {
    const parsedSymbols = normalizeSymbols(symbols);

    if (parsedSymbols.length === 0) {
      setError("Add at least one NSE stock symbol.");
      return;
    }

    if (parsedSymbols.length > 100) {
      setError("You can screen a maximum of 100 symbols per request.");
      return;
    }

    const score = Number(minScore);

    if (!Number.isFinite(score) || score < 0 || score > 100) {
      setError("Minimum score must be between 0 and 100.");
      return;
    }

    setLoading(true);
    setError("");
    setData(null);

    try {
      const response = await fetch(
        `${API_URL}/analysis/screen`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            symbols: parsedSymbols,
            trading_style: tradingStyle,
            capital: 25000,
            min_score: score,
          }),
          cache: "no-store",
        }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail ||
            `Screening failed (${response.status}).`
        );
      }

      setData(result as ScreenResponse);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to the STRATIQ API."
      );
    } finally {
      setLoading(false);
    }
  }

  function resetScreen() {
    setSymbols(initialSymbols);
    setStockQuery("");
    setTradingStyle("swing");
    setDirectionFilter("all");
    setMinScore("0");
    setSearch("");
    setData(null);
    setError("");
  }

  const filteredCandidates = useMemo(() => {
    if (!data) return [];

    return data.candidates.filter((candidate) => {
      const matchesSearch = candidate.symbol
        .toLowerCase()
        .includes(search.trim().toLowerCase());

      const direction =
        candidate.trade_idea?.direction?.toLowerCase() ||
        "neutral";

      const matchesDirection =
        directionFilter === "all" ||
        direction === directionFilter;

      return matchesSearch && matchesDirection;
    });
  }, [data, search, directionFilter]);

  const bullishCount =
    data?.candidates.filter(
      (item) =>
        item.trade_idea?.direction?.toLowerCase() === "bullish"
    ).length ?? 0;

  const bearishCount =
    data?.candidates.filter(
      (item) =>
        item.trade_idea?.direction?.toLowerCase() === "bearish"
    ).length ?? 0;

  const neutralCount =
    data?.candidates.filter((item) => {
      const direction =
        item.trade_idea?.direction?.toLowerCase();

      return !["bullish", "bearish"].includes(direction || "");
    }).length ?? 0;

  const lastUpdated =
    data?.candidates?.[0]?.context?.analysis_timestamp;

  return (
    <div className="flex min-h-screen bg-[#F5F8F6]">
      {/* Sidebar */}
      <aside className="hidden w-[250px] shrink-0 flex-col border-r border-gray-200 bg-white lg:flex">
        <Link
          href="/"
          className="flex h-20 items-center border-b border-gray-200 px-5"
        >
          <Brand />
        </Link>

        <p className="px-5 pb-2 pt-7 text-[10px] font-semibold uppercase tracking-widest text-gray-400">
          Workspace
        </p>

        <nav className="flex-1 space-y-1 px-3">
          {navigation.map((item) => {
            const Icon = item.icon;
            const active = item.href === "/screener";

            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3 py-3 text-[13px] font-medium transition ${
                  active
                    ? "border border-emerald-100 bg-emerald-50 text-emerald-800"
                    : "text-gray-600 hover:bg-gray-50"
                }`}
              >
                <Icon size={18} />
                {item.name}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-gray-200 p-4">
          <div className="flex items-center gap-2 text-xs text-gray-600">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            API-connected research
          </div>

          <p className="mt-2 text-[11px] text-gray-500">
            Research Only · No Execution
          </p>

          <p className="mt-2 text-[10px] text-gray-400">
            STRATIQ v0.1
          </p>
        </div>
      </aside>

      {/* Main */}
      <main className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-gray-200 bg-white/95 px-5 backdrop-blur sm:px-8">
          <div className="text-xs font-medium text-gray-500">
            STRATIQ
            <span className="mx-2 text-gray-300">/</span>
            Stock Screener
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-500">
            <Database size={15} />
            Historical market data
            <span
              className={`ml-1 h-2 w-2 rounded-full ${
                screenerLiveStatus === "connected"
                  ? "bg-emerald-500"
                  : screenerLiveStatus === "stale"
                  ? "bg-amber-400"
                  : screenerLiveStatus === "connecting"
                  ? "bg-amber-400 animate-pulse"
                  : "bg-red-500"
              }`} 
              title={`Live feed: ${screenerLiveStatus}`}
            />
          </div>
        </header>

        <div className="mx-auto max-w-[1600px] space-y-6 p-5 sm:p-8">
          {/* Page heading */}
          <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-emerald-700">
                Multi-Factor Ranker
              </p>

              <h1 className="mt-2 text-2xl font-semibold tracking-tight text-gray-900">
                NSE Quantitative Screener
              </h1>

              <p className="mt-1 text-sm text-gray-500">
                Screen supplied NSE symbols using STRATIQ&apos;s
                quantitative decision engine.
              </p>
            </div>

            <div className="flex items-center gap-2 rounded-lg border border-gray-200 bg-white px-3 py-2 text-xs text-gray-500">
              <ShieldCheck
                size={15}
                className="text-emerald-700"
              />
              Risk-controller validated candidates
            </div>
          </section>

          {/* Configuration */}
          <section className="rounded-xl border border-gray-200 bg-white p-5">
            <div className="mb-5 flex items-center gap-2">
              <Filter
                size={17}
                className="text-emerald-700"
              />

              <h2 className="text-sm font-semibold text-gray-900">
                Screening Configuration
              </h2>
            </div>

            <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
              {/* Stock selector */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <label className="text-xs font-medium text-gray-600">
                    NSE Stock Universe
                  </label>

                  <span className="text-[10px] text-gray-400">
                    {selectedSymbols.length} selected
                  </span>
                </div>

                <StockAutocomplete
                  value={stockQuery}
                  onChange={setStockQuery}
                  onSelect={addStock}
                  placeholder="Search company name or NSE symbol..."
                />

                {/* Selected stocks */}
                <div className="mt-4 flex min-h-10 flex-wrap gap-2">
                  {selectedSymbols.map((symbol) => (
                    <span
                      key={symbol}
                      className="inline-flex items-center gap-2 rounded-lg border border-emerald-100 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-800"
                    >
                      {cleanSymbol(symbol)}

                      <button
                        type="button"
                        onClick={() => removeStock(symbol)}
                        className="text-base leading-none text-emerald-700 transition hover:text-red-600"
                        aria-label={`Remove ${cleanSymbol(symbol)}`}
                      >
                        ×
                      </button>
                    </span>
                  ))}

                  {selectedSymbols.length === 0 && (
                    <p className="py-2 text-xs text-gray-400">
                      No stocks selected. Search to add stocks.
                    </p>
                  )}
                </div>

                <p className="mt-3 text-[11px] leading-5 text-gray-400">
                  Search by company name or NSE symbol. You can
                  select multiple stocks. Maximum 100 symbols per
                  request.
                </p>
              </div>

              {/* Parameters */}
              <div className="space-y-5">
                <div>
                  <label className="mb-2 block text-xs font-medium text-gray-600">
                    Trading Style
                  </label>

                  <div className="grid grid-cols-3 gap-2">
                    {(
                      ["swing", "intraday", "positional"] as const
                    ).map((style) => (
                      <button
                        key={style}
                        type="button"
                        onClick={() => setTradingStyle(style)}
                        className={`rounded-lg border px-2 py-3 text-xs font-semibold capitalize transition ${
                          tradingStyle === style
                            ? "border-emerald-800 bg-emerald-800 text-white"
                            : "border-gray-200 text-gray-600 hover:bg-gray-50"
                        }`}
                      >
                        {style}
                      </button>
                    ))}
                  </div>

                  {tradingStyle === "intraday" && (
                    <p className="mt-2 text-[11px] leading-5 text-amber-700">
                      Current market data is daily historical data.
                      Intraday trade analysis may be unavailable.
                    </p>
                  )}
                </div>

                <div>
                  <label className="mb-2 block text-xs font-medium text-gray-600">
                    Minimum Quant Score
                  </label>

                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={minScore}
                    onChange={(event) =>
                      setMinScore(event.target.value)
                    }
                    className="w-full rounded-lg border border-gray-200 bg-gray-50 px-3 py-2.5 text-sm outline-none transition focus:border-emerald-600 focus:bg-white"
                  />

                  <p className="mt-2 text-[10px] text-gray-400">
                    Range: 0–100
                  </p>
                </div>
              </div>
            </div>

            {/* Actions */}
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-gray-100 pt-4">
              <p className="text-[11px] text-gray-400">
                Research capital: ₹25,000 · No orders are placed
              </p>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={resetScreen}
                  className="rounded-lg border border-gray-200 px-4 py-2.5 text-xs font-semibold text-gray-600 transition hover:bg-gray-50"
                >
                  Reset
                </button>

                <button
                  type="button"
                  onClick={runScreen}
                  disabled={loading || selectedSymbols.length === 0}
                  className="flex items-center gap-2 rounded-lg bg-emerald-800 px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-900 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {loading ? (
                    <Loader2
                      size={15}
                      className="animate-spin"
                    />
                  ) : (
                    <Search size={15} />
                  )}

                  {loading ? "Screening..." : "Run Screener"}
                </button>
              </div>
            </div>
          </section>

          {/* Error */}
          {error && (
            <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4">
              <XCircle
                size={18}
                className="mt-0.5 text-red-600"
              />

              <div>
                <p className="text-sm font-semibold text-red-800">
                  Screening failed
                </p>

                <p className="mt-1 text-xs text-red-700">
                  {error}
                </p>
              </div>
            </div>
          )}

          {/* Loading */}
          {loading && (
            <div className="flex items-center justify-center gap-3 rounded-xl border border-gray-200 bg-white p-12 text-sm text-gray-500">
              <Loader2
                size={20}
                className="animate-spin text-emerald-700"
              />

              Analysing supplied symbols through the quantitative
              engine...
            </div>
          )}

          {/* Results */}
          {data && !loading && (
            <>
              {/* Metrics */}
              <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <Metric
                  label="Stocks Scanned"
                  value={data.total_scanned}
                  description="Symbols submitted to the engine"
                  icon={<Database size={18} />}
                />

                <Metric
                  label="Approved Candidates"
                  value={data.candidate_count}
                  description="Passed decision and risk checks"
                  icon={<CheckCircle2 size={18} />}
                  positive
                />

                <Metric
                  label="Rejected"
                  value={data.rejected_count}
                  description="Failed eligibility or risk checks"
                  icon={<XCircle size={18} />}
                />

                <Metric
                  label="Trading Style"
                  value={data.trading_style.toUpperCase()}
                  description={`Minimum score: ${data.min_score}`}
                  icon={<BarChart3 size={18} />}
                />
              </section>

              {/* Signal distribution */}
              <section className="grid gap-3 sm:grid-cols-3">
                <SignalCard
                  label="Bullish"
                  value={bullishCount}
                  color="green"
                />

                <SignalCard
                  label="Neutral"
                  value={neutralCount}
                  color="gray"
                />

                <SignalCard
                  label="Bearish"
                  value={bearishCount}
                  color="red"
                />
              </section>

              {/* Results table */}
              <section className="overflow-hidden rounded-xl border border-gray-200 bg-white">
                <div className="flex flex-col justify-between gap-4 border-b border-gray-100 p-5 lg:flex-row lg:items-center">
                  <div>
                    <h2 className="text-sm font-semibold text-gray-900">
                      Ranked NSE Opportunities
                    </h2>

                    <p className="mt-1 text-xs text-gray-500">
                      Sorted by quantitative ranking score.
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <div className="relative">
                      <Search
                        size={14}
                        className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
                      />

                      <input
                        value={search}
                        onChange={(event) =>
                          setSearch(event.target.value)
                        }
                        placeholder="Search symbol..."
                        className="w-44 rounded-lg border border-gray-200 py-2 pl-9 pr-3 text-xs outline-none transition focus:border-emerald-600"
                      />
                    </div>

                    <select
                      value={directionFilter}
                      onChange={(event) =>
                        setDirectionFilter(
                          event.target.value as DirectionFilter
                        )
                      }
                      className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-xs text-gray-600 outline-none"
                    >
                      <option value="all">All Signals</option>
                      <option value="bullish">Bullish</option>
                      <option value="neutral">Neutral</option>
                      <option value="bearish">Bearish</option>
                    </select>

                    <button
                      type="button"
                      onClick={runScreen}
                      disabled={loading}
                      title="Run screening again"
                      className="rounded-lg border border-gray-200 p-2 text-gray-500 transition hover:bg-gray-50 disabled:opacity-50"
                    >
                      <RefreshCw size={15} />
                    </button>
                  </div>
                </div>

                {screenerLiveError && (
                  <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                    {screenerLiveError}
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[1050px] text-left">
                    <thead className="bg-gray-50 text-[10px] uppercase tracking-wider text-gray-500">
                      <tr>
                        <th className="px-5 py-4 font-semibold">
                          Rank / Symbol
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Quant Score
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Direction
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Last Close
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Live Price
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          RSI
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Rel. Volume
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Entry
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Stop Loss
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Target 1
                        </th>
                        <th className="px-4 py-4 font-semibold">
                          Risk : Reward
                        </th>
                        <th className="px-5 py-4 font-semibold">
                          Research
                        </th>
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-gray-100">
                      {filteredCandidates.map(
                        (candidate, index) => {
                          const idea = candidate.trade_idea;

                          const direction =
                            idea?.direction?.toLowerCase() ||
                            "neutral";

                          const score = candidate.ranking?.score;

                          return (
                            <tr
                              key={candidate.symbol}
                              className="transition hover:bg-gray-50"
                            >
                              <td className="px-5 py-4">
                                <div className="flex items-center gap-3">
                                  <span className="text-xs tabular-nums text-gray-400">
                                    {candidate.ranking?.rank ??
                                      index + 1}
                                  </span>

                                  <div>
                                    <p className="text-sm font-semibold text-gray-900">
                                      {cleanSymbol(candidate.symbol)}
                                    </p>

                                    <p className="text-[10px] text-gray-400">
                                      NSE · {candidate.trading_style}
                                    </p>
                                  </div>
                                </div>
                              </td>

                              <td className="px-4 py-4">
                                <div className="flex items-center gap-2">
                                  <span className="text-sm font-bold tabular-nums text-gray-900">
                                    {formatNumber(score)}
                                  </span>

                                  <div className="h-1.5 w-12 overflow-hidden rounded-full bg-gray-100">
                                    <div
                                      className="h-full rounded-full bg-emerald-600"
                                      style={{
                                        width: `${Math.min(
                                          100,
                                          Math.max(0, score ?? 0)
                                        )}%`,
                                      }}
                                    />
                                  </div>
                                </div>
                              </td>

                              <td className="px-4 py-4">
                                <DirectionBadge
                                  direction={direction}
                                />
                              </td>

                              <td className="px-4 py-4 text-xs font-medium tabular-nums text-gray-800">
                                {formatPrice(
                                  candidate.context?.ohlcv?.close
                                )}
                              </td>

                              <td className="px-4 py-4 text-xs font-medium tabular-nums text-gray-800">
                                {(() => {
                                  const clean = candidate.symbol.replace(
                                    ".NS",
                                    ""
                                  );
                                  const tick = screenerLivePrices[clean];
                                  return tick
                                    ? `₹${tick.price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`
                                    : "—";
                                })()}
                              </td>

                              <td className="px-4 py-4 text-xs tabular-nums text-gray-700">
                                {formatNumber(
                                  candidate.context?.indicators
                                    ?.rsi_14?.current
                                )}
                              </td>

                              <td className="px-4 py-4 text-xs tabular-nums text-gray-700">
                                {candidate.context?.liquidity
                                  ?.relative_volume != null
                                  ? `${formatNumber(
                                      candidate.context.liquidity
                                        .relative_volume
                                    )}x`
                                  : "—"}
                              </td>

                              <td className="px-4 py-4 text-xs tabular-nums text-gray-700">
                                {formatPrice(idea?.entry_price)}
                              </td>

                              <td className="px-4 py-4 text-xs tabular-nums text-red-700">
                                {formatPrice(idea?.stop_loss)}
                              </td>

                              <td className="px-4 py-4 text-xs tabular-nums text-emerald-700">
                                {formatPrice(idea?.target_1)}
                              </td>

                              <td className="px-4 py-4 text-xs font-semibold tabular-nums text-gray-800">
                                {formatNumber(
                                  idea?.risk_reward_ratio
                                )}
                                x
                              </td>

                              <td className="px-5 py-4">
                                <Link
                                  href={`/analysis?symbol=${encodeURIComponent(
                                    candidate.symbol
                                  )}&style=${encodeURIComponent(
                                    candidate.trading_style
                                  )}`}
                                  className="inline-flex items-center gap-1 rounded-lg border border-gray-200 px-3 py-2 text-[11px] font-semibold text-emerald-800 transition hover:border-emerald-300 hover:bg-emerald-50"
                                >
                                  Analyse
                                  <ArrowUpRight size={13} />
                                </Link>
                              </td>
                            </tr>
                          );
                        }
                      )}

                      {filteredCandidates.length === 0 && (
                        <tr>
                          <td
                            colSpan={11}
                            className="px-5 py-12 text-center text-sm text-gray-400"
                          >
                            No candidates match the selected
                            filters.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>

                <div className="border-t border-gray-100 px-5 py-3 text-[11px] text-gray-400">
                  Showing {filteredCandidates.length} of{" "}
                  {data.candidate_count} approved candidates.
                </div>
              </section>

              {/* Rejected stocks */}
              {data.rejected.length > 0 && (
                <section className="rounded-xl border border-gray-200 bg-white p-5">
                  <h2 className="text-sm font-semibold text-gray-900">
                    Rejected Stocks
                  </h2>

                  <p className="mt-1 text-xs text-gray-500">
                    These symbols did not pass all decision,
                    eligibility or independent risk checks.
                  </p>

                  <div className="mt-4 space-y-2">
                    {data.rejected.map((item) => (
                      <div
                        key={item.symbol}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-gray-50 px-4 py-3"
                      >
                        <span className="text-xs font-semibold text-gray-800">
                          {cleanSymbol(item.symbol)}
                        </span>

                        <span className="text-xs text-gray-500">
                          {(item as Candidate & {
                            screening_rejection_reason?: string;
                          }).screening_rejection_reason ||
                            "Did not qualify as a trade candidate."}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {/* Data information */}
              <section className="rounded-xl border border-gray-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2 text-xs text-gray-600">
                    <Database
                      size={15}
                      className="text-emerald-700"
                    />

                    Source: Yahoo Finance historical OHLCV
                  </div>

                  <div className="text-[11px] text-gray-400">
                    Analysis timestamp:{" "}
                    {lastUpdated
                      ? new Date(lastUpdated).toLocaleString(
                          "en-IN",
                          { timeZone: "Asia/Kolkata" }
                        )
                      : "Unavailable"}
                  </div>
                </div>

                <p className="mt-3 text-[11px] leading-5 text-gray-400">
                  Results cover only the symbols submitted. Data is
                  historical and is not guaranteed to be real-time
                  exchange data. Intraday analysis requires suitable
                  intraday market data. Quantitative scores and trade
                  proposals are research outputs, not guarantees of
                  performance or investment advice.
                </p>
              </section>
            </>
          )}

          {/* Initial state */}
          {!data && !loading && !error && (
            <section className="rounded-xl border border-dashed border-gray-300 bg-white px-5 py-16 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-gray-100">
                <BarChart3
                  size={22}
                  className="text-gray-500"
                />
              </div>

              <h2 className="mt-4 text-sm font-semibold text-gray-800">
                Ready to screen the market
              </h2>

              <p className="mx-auto mt-2 max-w-md text-xs leading-5 text-gray-500">
                Select NSE stocks, choose a trading style and run
                the quantitative screening engine to see ranked
                candidates.
              </p>

              <button
                type="button"
                onClick={runScreen}
                disabled={selectedSymbols.length === 0}
                className="mt-5 rounded-lg bg-emerald-800 px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-900 disabled:opacity-50"
              >
                Run Initial Screening
              </button>
            </section>
          )}
        </div>

        <footer className="border-t border-gray-200 bg-white px-8 py-4 text-[10px] text-gray-400">
          STRATIQ · Quantitative Research Terminal · Research only ·
          No order execution
        </footer>
      </main>
    </div>
  );
}

/* Metric card */
function Metric({
  label,
  value,
  description,
  icon,
  positive = false,
}: {
  label: string;
  value: string | number;
  description: string;
  icon: ReactNode;
  positive?: boolean;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-gray-500">
          {label}
        </p>

        <span
          className={
            positive ? "text-emerald-700" : "text-gray-400"
          }
        >
          {icon}
        </span>
      </div>

      <p className="mt-3 text-2xl font-semibold tracking-tight text-gray-900">
        {value}
      </p>

      <p className="mt-2 text-[11px] text-gray-400">
        {description}
      </p>
    </div>
  );
}

/* Signal card */
function SignalCard({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: "green" | "gray" | "red";
}) {
  const styles = {
    green:
      "border-emerald-100 bg-emerald-50 text-emerald-800",
    gray: "border-gray-200 bg-white text-gray-700",
    red: "border-red-100 bg-red-50 text-red-800",
  };

  return (
    <div className={`rounded-xl border p-4 ${styles[color]}`}>
      <p className="text-xs font-medium">
        {label} Signals
      </p>

      <p className="mt-2 text-2xl font-bold tabular-nums">
        {value}
      </p>
    </div>
  );
}

/* Direction badge */
function DirectionBadge({
  direction,
}: {
  direction: string;
}) {
  if (direction === "bullish") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-semibold capitalize text-emerald-800">
        <ArrowUp size={12} />
        Bullish
      </span>
    );
  }

  if (direction === "bearish") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-1 text-[10px] font-semibold capitalize text-red-700">
        <ArrowDown size={12} />
        Bearish
      </span>
    );
  }

  return (
    <span className="rounded-full bg-gray-100 px-2.5 py-1 text-[10px] font-semibold capitalize text-gray-600">
      Neutral
    </span>
  );
}

