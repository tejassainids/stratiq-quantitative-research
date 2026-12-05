
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, BarChart3, Bell, BriefcaseBusiness, ChevronDown,
  ChevronRight, CircleHelp, LayoutDashboard, Search, Settings,
  ShieldCheck, SlidersHorizontal, TrendingUp, Wallet, RefreshCw,
  ArrowUpRight, ArrowDownRight, Menu, X, Database, FlaskConical,
  Clock3, AlertTriangle, CheckCircle2, XCircle
} from "lucide-react";
import StockAutocomplete from "./components/stock-autocomplete";
import { useLiveMarket } from "@/hooks/useLiveMarket";
const API =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

type Screen =
  | "Dashboard"
  | "Stock Screener"
  | "Stock Analysis"
  | "Portfolio & Risk"
  | "Trade Research"
  | "Settings";

type AnyRecord = Record<string, any>;

const navigation: { label: Screen; icon: any }[] = [
  { label: "Dashboard", icon: LayoutDashboard },
  { label: "Stock Screener", icon: SlidersHorizontal },
  { label: "Stock Analysis", icon: BarChart3 },
  { label: "Portfolio & Risk", icon: Wallet },
  { label: "Trade Research", icon: FlaskConical },
  { label: "Settings", icon: Settings },
];

const defaultSymbols = [
  "RELIANCE.NS", "TCS.NS", "INFY.NS",
  "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS",
  "LT.NS", "ITC.NS"
];

const money = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value)
    ? `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`
    : "—";

const number = (value: unknown, digits = 2) =>
  typeof value === "number" && Number.isFinite(value)
    ? value.toFixed(digits)
    : "—";

const percent = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value)
    ? `${value.toFixed(2)}%`
    : "—";

const titleSymbol = (symbol: string) => symbol.replace(".NS", "");

function Card({
  title, subtitle, children, className = ""
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-xl border border-[#DCE8E1] bg-white ${className}`}>
      <div className="flex items-center justify-between border-b border-[#E8F0EB] px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-[#1E352F]">{title}</h2>
          {subtitle && <p className="mt-1 text-xs text-[#8BA79B]">{subtitle}</p>}
        </div>
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

function Metric({
  label, value, note, icon: Icon
}: {
  label: string; value: string; note?: string; icon?: any;
}) {
  return (
    <div className="rounded-xl border border-[#DCE8E1] bg-white p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-[#71877C]">{label}</span>
        {Icon && <Icon size={17} className="text-[#8BA79B]" />}
      </div>
      <div className="mt-3 text-2xl font-semibold tracking-tight text-[#142C2A]">{value}</div>
      {note && <div className="mt-2 text-xs text-[#8BA79B]">{note}</div>}
    </div>
  );
}

function Status({ children, good = false }: {
  children: React.ReactNode; good?: boolean;
}) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${
      good ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"
    }`}>
      {children}
    </span>
  );
}

function EmptyState({ title, description }: {
  title: string; description: string;
}) {
  return (
    <div className="flex min-h-52 flex-col items-center justify-center rounded-lg border border-dashed border-[#DCE8E1] px-6 text-center">
      <Database size={25} className="mb-3 text-[#B5C8BE]" />
      <p className="text-sm font-semibold text-[#36534A]">{title}</p>
      <p className="mt-2 max-w-md text-xs leading-5 text-[#8BA79B]">{description}</p>
    </div>
  );
}

export default function Home() {
  const [screen, setScreen] = useState<Screen>("Dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [symbols, setSymbols] = useState(defaultSymbols.join(", "));
  const [style, setStyle] = useState("swing");
  const [capital, setCapital] = useState("25000");
  const [minScore, setMinScore] = useState("0");
  const [search, setSearch] = useState("");
  const [directionFilter, setDirectionFilter] = useState("all");

  const [screenData, setScreenData] = useState<AnyRecord | null>(null);
  const [analysisData, setAnalysisData] = useState<AnyRecord | null>(null);
  const [analysisSymbol, setAnalysisSymbol] = useState("RELIANCE.NS");
  const [analysisQuery, setAnalysisQuery] = useState("");

  const [loadingScreen, setLoadingScreen] = useState(false);
  const [loadingAnalysis, setLoadingAnalysis] = useState(false);
  const [error, setError] = useState("");

  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");

  // Live market data (WebSocket) for NSE symbols.
  const liveSymbols = defaultSymbols.map((s) => s.replace(".NS", ""));
  const {
    status: liveStatus,
    prices: livePrices,
    subscribedSymbols: liveSubscribed,
    error: liveError,
  } = useLiveMarket(liveSymbols);

  const checkApi = useCallback(async () => {
    try {
      const response = await fetch(`${API}/health`, { cache: "no-store" });
      if (!response.ok) throw new Error("API unavailable");
      setApiStatus("online");
    } catch {
      setApiStatus("offline");
    }
  }, []);

  useEffect(() => {
    checkApi();
  }, [checkApi]);

  const runScreening = useCallback(async () => {
    setLoadingScreen(true);
    setError("");
    try {
      const requestedSymbols = symbols
        .split(/[,\n]/)
        .map((item) => item.trim().toUpperCase())
        .filter(Boolean);

      const response = await fetch(`${API}/analysis/screen`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          symbols: requestedSymbols,
          trading_style: style,
          capital: Number(capital),
          min_score: Number(minScore),
        }),
      });

      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Screening request failed.");
      }
      setScreenData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to screen stocks.");
    } finally {
      setLoadingScreen(false);
    }
  }, [symbols, style, capital, minScore]);

  const runAnalysis = useCallback(async (symbol?: string) => {
    const selected = (symbol || analysisSymbol).trim().toUpperCase();
    if (!selected) return;

    setAnalysisSymbol(selected);
    setLoadingAnalysis(true);
    setError("");

    try {
      const response = await fetch(`${API}/analysis/stock`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          symbol: selected,
          trading_style: style,
          capital: Number(capital),
        }),
      });

      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Stock analysis failed.");
      }
      setAnalysisData(result);
      setScreen("Stock Analysis");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to analyse stock.");
    } finally {
      setLoadingAnalysis(false);
    }
  }, [analysisSymbol, style, capital]);

  useEffect(() => {
    if (apiStatus === "online" && !screenData) {
      runScreening();
    }
  }, [apiStatus, screenData, runScreening]);

  const candidates: AnyRecord[] = screenData?.candidates || [];
  const rejected: AnyRecord[] = screenData?.rejected || [];

  const filteredCandidates = useMemo(() => {
    return candidates.filter((item) => {
      const symbol = item.symbol || "";
      const direction = item.trade_idea?.direction || "unknown";
      const matchesSearch = symbol.toLowerCase().includes(search.toLowerCase());
      const matchesDirection =
        directionFilter === "all" || direction === directionFilter;
      return matchesSearch && matchesDirection;
    });
  }, [candidates, search, directionFilter]);

  const navigate = (next: Screen) => {
    setScreen(next);
    setMobileOpen(false);
    setError("");
  };

  const openStock = (symbol: string) => {
    setAnalysisSymbol(symbol);
    runAnalysis(symbol);
  };

  const heading = {
    "Dashboard": "Market & Research Overview",
    "Stock Screener": "NSE Quantitative Screener",
    "Stock Analysis": "Deep Quantitative Analysis",
    "Portfolio & Risk": "Portfolio & Risk Management",
    "Trade Research": "Trade Research Workspace",
    "Settings": "Platform Settings",
  }[screen];

  return (
    <div className="min-h-screen bg-[#F5F8F6] text-[#1E352F]">
      {mobileOpen && (
        <button
          className="fixed inset-0 z-30 bg-slate-950/30 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <aside className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-[#DCE8E1] bg-white transition-transform lg:translate-x-0 ${
        mobileOpen ? "translate-x-0" : "-translate-x-full"
      }`}>
        <div className="flex h-20 items-center justify-between border-b border-[#E8F0EB] px-6">
          <div>
            <div className="text-2xl font-bold tracking-[0.16em] text-[#142C2A]">STRATIQ</div>
            <div className="mt-0.5 text-[9px] font-semibold tracking-[0.2em] text-[#8BA79B]">
              NSE RESEARCH TERMINAL
            </div>
          </div>
          <button className="lg:hidden" onClick={() => setMobileOpen(false)}>
            <X size={19} />
          </button>
        </div>

        <div className="px-4 pt-7">
          <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.16em] text-[#8BA79B]">
            WORKSPACE
          </p>
          <nav className="space-y-1">
            {navigation.map(({ label, icon: Icon }) => (
              <button
                key={label}
                onClick={() => navigate(label)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left text-sm transition ${
                  screen === label
                    ? "bg-emerald-50 font-semibold text-emerald-800"
                    : "text-[#71877C] hover:bg-[#F5F8F6] hover:text-[#1E352F]"
                }`}
              >
                <Icon size={17} />
                {label}
                {screen === label && <ChevronRight size={15} className="ml-auto" />}
              </button>
            ))}
          </nav>
        </div>

        <div className="mt-auto border-t border-[#E8F0EB] p-5">
          <div className="flex items-center gap-2 text-xs text-[#71877C]">
            <span className={`h-2 w-2 rounded-full ${
              apiStatus === "online" ? "bg-emerald-500" :
              apiStatus === "offline" ? "bg-red-500" : "bg-amber-400"
            }`} />
            API {apiStatus === "online" ? "Connected" :
              apiStatus === "offline" ? "Disconnected" : "Checking"}
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-[#71877C]">
            <span className={`h-2 w-2 rounded-full ${
              liveStatus === "connected" ? "bg-emerald-500" :
              liveStatus === "stale" ? "bg-amber-400" :
              liveStatus === "connecting" ? "bg-amber-400" : "bg-red-500"
            }`} />
            Live Feed {liveStatus === "connected" ? "Connected" :
              liveStatus === "stale" ? "Stale (no ticks)" :
              liveStatus === "connecting" ? "Connecting…" : "Disconnected"}
          </div>
          <div className="mt-3 text-[11px] text-[#8BA79B]">
            Research Only · No Execution
          </div>
          <div className="mt-1 text-[10px] text-[#B5C8BE]">
            Measure. Model. Decide.
          </div>
        </div>
      </aside>

      <main className="min-h-screen lg:pl-64">
        <header className="sticky top-0 z-20 flex h-20 items-center justify-between border-b border-[#DCE8E1] bg-white/95 px-5 backdrop-blur md:px-8">
          <div className="flex items-center gap-3">
            <button className="lg:hidden" onClick={() => setMobileOpen(true)}>
              <Menu size={21} />
            </button>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-[#142C2A]">{heading}</h1>
              <p className="mt-1 text-[11px] text-[#8BA79B]">
                STRATIQ / Research / {screen}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden text-xs text-[#8BA79B] sm:block">NSE Research</span>
            <button
              onClick={() => {
                checkApi();
                runScreening();
              }}
              className="rounded-lg border border-[#DCE8E1] p-2 text-[#71877C] hover:bg-[#F5F8F6]"
              title="Refresh data"
            >
              <RefreshCw size={16} />
            </button>
            <div className="hidden h-8 w-8 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-[#526B61] sm:flex">
              ST
            </div>
          </div>
        </header>

        <div className="mx-auto max-w-[1600px] space-y-6 p-5 md:p-8">
          {error && (
            <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              <AlertTriangle size={18} className="mt-0.5 shrink-0" />
              <div>{error}</div>
              <button className="ml-auto" onClick={() => setError("")}>×</button>
            </div>
          )}

          {apiStatus === "offline" && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              Backend is not reachable. Start FastAPI on port 8000 to load research data.
            </div>
          )}

          {screen === "Dashboard" && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-[#1E352F]">Quantitative research dashboard</h2>
                  <p className="mt-1 text-xs text-[#8BA79B]">
                    Screening results from the connected research engine
                  </p>
                </div>
                <Status good={apiStatus === "online"}>
                  {apiStatus === "online" ? "Research API connected" : "Waiting for API"}
                </Status>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Metric label="Stocks screened" value={String(screenData?.total_scanned ?? "—")} icon={Search} note="Symbols in the current screening request" />
                <Metric label="Trade candidates" value={String(screenData?.candidate_count ?? "—")} icon={TrendingUp} note="Passed decision and risk checks" />
                <Metric label="Rejected" value={String(screenData?.rejected_count ?? "—")} icon={ShieldCheck} note="Did not pass eligibility checks" />
                <Metric label="Trading style" value={style.toUpperCase()} icon={Activity} note="Selected analysis configuration" />
              </div>

              <div className="grid gap-6 xl:grid-cols-3">
                <Card title="Top-ranked NSE opportunities" subtitle="Live API response · Sorted by quantitative score" className="xl:col-span-2">
                  {loadingScreen ? (
                    <p className="py-10 text-center text-sm text-[#8BA79B]">Screening stocks…</p>
                  ) : candidates.length ? (
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[650px] text-left text-xs">
                        <thead className="text-[10px] uppercase tracking-wider text-[#8BA79B]">
                          <tr>
                            <th className="pb-3">Symbol</th>
                            <th className="pb-3">Score</th>
                            <th className="pb-3">Direction</th>
                            <th className="pb-3">Entry</th>
                            <th className="pb-3">Stop loss</th>
                            <th className="pb-3">Risk / reward</th>
                          </tr>
                        </thead>
                        <tbody>
                          {candidates.slice(0, 8).map((item) => (
                            <tr key={item.symbol} className="border-t border-[#E8F0EB]">
                              <td className="py-3 font-semibold text-[#1E352F]">
                                <button onClick={() => openStock(item.symbol)} className="hover:text-emerald-800">
                                  {titleSymbol(item.symbol)}
                                </button>
                              </td>
                              <td className="py-3 font-semibold">{number(item.ranking?.score)}</td>
                              <td className="py-3"><Status good={item.trade_idea?.direction === "bullish"}>{item.trade_idea?.direction || "—"}</Status></td>
                              <td className="py-3">{money(item.trade_idea?.entry_price)}</td>
                              <td className="py-3">{money(item.trade_idea?.stop_loss)}</td>
                              <td className="py-3">{number(item.trade_idea?.risk_reward_ratio)}R</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <EmptyState title="No trade candidates returned" description="Run a stock screen with supported symbols. The engine may legitimately return no trade." />
                  )}
                </Card>

                <Card title="Research configuration" subtitle="Change the parameters used by the engine">
                  <div className="space-y-4">
                    <label className="block text-xs font-medium text-[#526B61]">
                      Trading style
                      <select value={style} onChange={(e) => setStyle(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-500">
                        <option value="swing">Swing</option>
                        <option value="intraday">Intraday</option>
                        <option value="positional">Positional</option>
                      </select>
                    </label>
                    <label className="block text-xs font-medium text-[#526B61]">
                      Research capital (₹)
                      <input value={capital} onChange={(e) => setCapital(e.target.value)} type="number" min="1" className="mt-2 w-full rounded-lg border border-[#DCE8E1] px-3 py-2.5 text-sm outline-none focus:border-emerald-500" />
                    </label>
                    <button onClick={runScreening} disabled={loadingScreen} className="w-full rounded-lg bg-[#102A27] px-4 py-3 text-sm font-semibold text-white hover:bg-[#1B443D] disabled:opacity-50">
                      {loadingScreen ? "Screening…" : "Run quantitative screen"}
                    </button>
                    <p className="text-[11px] leading-5 text-[#8BA79B]">
                      The current data provider supplies daily historical data. Intraday analysis requires a suitable intraday data feed.
                    </p>
                  </div>
                </Card>
              </div>

              <div className="grid gap-6 md:grid-cols-2">
                <Card title="Live NSE prices" subtitle="WebSocket live feed · Angel One SmartAPI">
                  {liveError && (
                    <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                      {liveError}
                    </div>
                  )}
                  <div className="space-y-2">
                    {liveSubscribed.length === 0 ? (
                      <p className="text-xs text-[#8BA79B]">
                        No symbols subscribed. Live feed connects on first symbol.
                      </p>
                    ) : (
                      <div className="space-y-1">
                        {defaultSymbols.map((symbol) => {
                          const clean = symbol.replace(".NS", "");
                          const tick = livePrices[clean];
                          return (
                            <div
                              key={symbol}
                              className="flex items-center justify-between px-3 py-2 rounded-lg border border-[#E8F0EB] bg-white text-xs"
                            >
                                <span className="font-semibold text-[#1E352F]">
                                  {titleSymbol(symbol)}
                                </span>
                              <div className="flex items-center gap-2">
                                {tick ? (
                                  <>
                                    <span className="font-mono font-semibold text-[#142C2A]">
                                      ₹{tick.price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}
                                    </span>
                                    <span className="text-[10px] text-[#8BA79B]">
                                      {new Date(tick.updatedAt).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })}
                                    </span>
                                  </>
                                ) : (
                                  <span className="text-[10px] text-[#8BA79B]">—</span>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                  <p className="mt-3 text-[10px] text-[#8BA79B]">
                    {liveStatus === "connected"
                      ? "Receiving live ticks via WebSocket."
                      : liveStatus === "stale"
                      ? "Connected but no recent ticks (NSE may be closed)."
                      : liveStatus === "connecting"
                      ? "Establishing WebSocket connection…"
                      : "Live feed disconnected. Backend must be running with Angel One credentials."}
                  </p>
                </Card>
                <Card title="Portfolio telemetry" subtitle="No portfolio account is connected">
                  <EmptyState title="Portfolio data unavailable" description="Allocated capital, exposure, drawdown, beta and Sharpe ratio require portfolio positions and transaction history." />
                </Card>
              </div>
            </div>
          )}

          {screen === "Stock Screener" && (
            <div className="space-y-6">
              <Card title="Multi-factor stock ranker" subtitle="Enter the NSE symbols you want the engine to evaluate">
                <div className="grid gap-4 lg:grid-cols-2">
                  <label className="text-xs font-medium text-[#526B61]">
                    NSE symbols
                    <textarea value={symbols} onChange={(e) => setSymbols(e.target.value)} rows={3} className="mt-2 w-full rounded-lg border border-[#DCE8E1] p-3 text-sm outline-none focus:border-emerald-500" placeholder="RELIANCE.NS, TCS.NS, INFY.NS" />
                  </label>
                  <div className="space-y-4">
                    <label className="block text-xs font-medium text-[#526B61]">
                      Trading style
                      <select value={style} onChange={(e) => setStyle(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] bg-white px-3 py-2.5 text-sm">
                        <option value="swing">Swing</option>
                        <option value="intraday">Intraday</option>
                        <option value="positional">Positional</option>
                      </select>
                    </label>
                    <div className="grid grid-cols-2 gap-3">
                      <label className="text-xs font-medium text-[#526B61]">
                        Capital (₹)
                        <input type="number" value={capital} onChange={(e) => setCapital(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] px-3 py-2.5 text-sm" />
                      </label>
                      <label className="text-xs font-medium text-[#526B61]">
                        Minimum score
                        <input type="number" min="0" max="100" value={minScore} onChange={(e) => setMinScore(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] px-3 py-2.5 text-sm" />
                      </label>
                    </div>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap items-center gap-3">
                  <button onClick={runScreening} disabled={loadingScreen} className="rounded-lg bg-[#102A27] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1B443D] disabled:opacity-50">
                    {loadingScreen ? "Screening…" : "Run screener"}
                  </button>
                  <button onClick={() => { setSymbols(defaultSymbols.join(", ")); setMinScore("0"); setSearch(""); setDirectionFilter("all"); }} className="rounded-lg border border-[#DCE8E1] px-5 py-2.5 text-sm text-[#526B61] hover:bg-[#F5F8F6]">
                    Reset filters
                  </button>
                </div>
              </Card>

              <div className="grid gap-4 sm:grid-cols-3">
                <Metric label="Total scanned" value={String(screenData?.total_scanned ?? "—")} />
                <Metric label="Approved candidates" value={String(screenData?.candidate_count ?? "—")} />
                <Metric label="Rejected" value={String(screenData?.rejected_count ?? "—")} />
              </div>

              <Card title="Screening results" subtitle="Values shown only when returned by the quantitative API">
                <div className="mb-4 flex flex-wrap gap-3">
                  <div className="relative min-w-48 flex-1">
                    <Search size={15} className="absolute left-3 top-3 text-[#8BA79B]" />
                    <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search symbol…" className="w-full rounded-lg border border-[#DCE8E1] py-2.5 pl-9 pr-3 text-sm" />
                  </div>
                  <select value={directionFilter} onChange={(e) => setDirectionFilter(e.target.value)} className="rounded-lg border border-[#DCE8E1] bg-white px-3 py-2 text-sm">
                    <option value="all">All directions</option>
                    <option value="bullish">Bullish</option>
                    <option value="bearish">Bearish</option>
                    <option value="neutral">Neutral</option>
                  </select>
                </div>
                {loadingScreen ? <p className="py-10 text-center text-sm text-[#8BA79B]">Loading screening results…</p> :
                  filteredCandidates.length ? (
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[750px] text-left text-xs">
                        <thead className="text-[10px] uppercase tracking-wider text-[#8BA79B]">
                          <tr>
                            <th className="pb-3">Symbol</th>
                            <th className="pb-3">Quant score</th>
                            <th className="pb-3">Price</th>
                            <th className="pb-3">RSI</th>
                            <th className="pb-3">Relative volume</th>
                            <th className="pb-3">Direction</th>
                            <th className="pb-3">Research</th>
                          </tr>
                        </thead>
                        <tbody>
                          {filteredCandidates.map((item) => {
                            const ctx = item.context || {};
                            const idea = item.trade_idea || {};
                            return (
                              <tr key={item.symbol} className="border-t border-[#E8F0EB]">
                                <td className="py-3 font-semibold">{titleSymbol(item.symbol)}</td>
                                <td className="py-3">{number(item.ranking?.score)}</td>
                                <td className="py-3">{money(ctx.ohlcv?.close)}</td>
                                <td className="py-3">{number(ctx.indicators?.rsi_14?.current)}</td>
                                <td className="py-3">{number(idea.liquidity?.relative_volume ?? ctx.liquidity?.relative_volume)}x</td>
                                <td className="py-3"><Status good={idea.direction === "bullish"}>{idea.direction || "—"}</Status></td>
                                <td className="py-3">
                                  <button onClick={() => openStock(item.symbol)} className="font-semibold text-emerald-800 hover:underline">Analyse</button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  ) : <EmptyState title="No matching candidates" description="Run the screener or adjust your search and direction filters." />
                }
              </Card>

              {rejected.length > 0 && (
                <Card title="Rejected opportunities" subtitle="These symbols did not pass the engine's decision or risk checks">
                  <div className="space-y-2">
                    {rejected.map((item) => (
                      <div key={item.symbol} className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E8F0EB] py-3 text-xs">
                        <span className="font-semibold">{titleSymbol(item.symbol)}</span>
                        <span className="text-[#8BA79B]">{item.screening_rejection_reason || item.decision || "Not eligible"}</span>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
              <p className="text-[11px] text-[#8BA79B]">This screen evaluates only the symbols entered above. It does not represent a complete NSE-wide scan.</p>
            </div>
          )}

          {screen === "Stock Analysis" && (
            <div className="space-y-6">
              <Card title="Instrument research" subtitle="Analyse any supported NSE ticker">
                <div className="flex flex-col gap-3 sm:flex-row">
                  <StockAutocomplete
  value={analysisQuery}
  onChange={setAnalysisQuery}
  onSelect={setAnalysisSymbol}
  placeholder="Search company name or NSE symbol..."
/>
                  <button onClick={() => runAnalysis()} disabled={loadingAnalysis} className="rounded-lg bg-[#102A27] px-6 py-3 text-sm font-semibold text-white disabled:opacity-50">
                    {loadingAnalysis ? "Analysing…" : "Run analysis"}
                  </button>
                </div>
              </Card>

              {analysisData ? (() => {
                const ctx = analysisData.context || {};
                const idea = analysisData.trade_idea || {};
                const indicators = ctx.indicators || idea.indicators || {};
                const forecasts = ctx.ml_forecast?.forecasts || idea.ml_forecasts || {};
                const risk = idea.risk_validation || {};
                return (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h2 className="text-xl font-semibold text-[#142C2A]">{titleSymbol(analysisData.symbol || analysisSymbol)}</h2>
                        <p className="mt-1 text-xs text-[#8BA79B]">{analysisData.trading_style || style} research · {ctx.ohlcv?.date || "Date unavailable"}</p>
                      </div>
                      <Status good={idea.direction === "bullish"}>{idea.direction || analysisData.decision || "No signal"}</Status>
                    </div>

                    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                      <Metric label="Last close" value={money(ctx.ohlcv?.close)} note="Daily historical data" />
                      <Metric label="Quant score" value={number(analysisData.ranking?.score)} note="Engine ranking score" />
                      <Metric label="RSI (14)" value={number(indicators.rsi_14?.current)} note="Technical momentum" />
                      <Metric label="Relative volume" value={`${number(idea.liquidity?.relative_volume ?? ctx.liquidity?.relative_volume)}x`} note="Versus 20-day average" />
                    </div>

                    <div className="grid gap-6 xl:grid-cols-3">
                      <Card title="Research trade levels" subtitle="Proposal from the decision engine" className="xl:col-span-2">
                        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                          {[
                            ["Entry price", money(idea.entry_price)],
                            ["Entry zone", idea.entry_zone ? `${money(idea.entry_zone.low)} – ${money(idea.entry_zone.high)}` : "—"],
                            ["Stop loss", money(idea.stop_loss)],
                            ["Target 1", money(idea.target_1)],
                            ["Target 2", money(idea.target_2)],
                            ["Target 3", money(idea.target_3)],
                            ["Quantity", idea.quantity ?? "—"],
                            ["Maximum planned loss", money(idea.max_loss)],
                            ["Risk / reward", idea.risk_reward_ratio ? `${number(idea.risk_reward_ratio)} : 1` : "—"],
                          ].map(([label, value]) => (
                            <div key={label} className="rounded-lg bg-[#F5F8F6] p-4">
                              <p className="text-xs text-[#8BA79B]">{label}</p>
                              <p className="mt-2 text-base font-semibold text-[#1E352F]">{value}</p>
                            </div>
                          ))}
                        </div>
                        <div className="mt-4 flex items-center gap-2 text-xs">
                          {risk.approved ? <CheckCircle2 size={16} className="text-emerald-600" /> : <XCircle size={16} className="text-red-500" />}
                          <span className="text-[#526B61]">Risk controller: {risk.status || "Status unavailable"}</span>
                        </div>
                      </Card>

                      <Card title="Technical indicators" subtitle="Latest daily indicator readings">
                        <div className="space-y-4">
                          {[
                            ["SMA 10", indicators.sma_10?.current],
                            ["SMA 20", indicators.sma_20?.current],
                            ["SMA 50", indicators.sma_50?.current],
                            ["EMA 10", indicators.ema_10?.current],
                            ["EMA 20", indicators.ema_20?.current],
                            ["MACD", indicators.macd?.macd],
                            ["MACD signal", indicators.macd?.signal],
                            ["ATR 14", indicators.atr_14?.current],
                          ].map(([label, value]) => (
                            <div key={String(label)} className="flex justify-between border-b border-[#E8F0EB] pb-2 text-xs">
                              <span className="text-[#71877C]">{label}</span>
                              <span className="font-semibold text-[#1E352F]">{number(value)}</span>
                            </div>
                          ))}
                        </div>
                      </Card>
                    </div>

                    <Card title="Experimental ML forecasts" subtitle="Model estimates, not guaranteed future prices or calibrated probabilities">
                      {Object.keys(forecasts).length ? (
                        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                          {["1_sessions", "5_sessions", "10_sessions", "20_sessions"].map((key) => {
                            const forecast = forecasts[key];
                            const valid = forecast?.available && Number.isFinite(forecast.predicted_price);
                            return (
                              <div key={key} className="rounded-lg border border-[#DCE8E1] p-4">
                                <p className="text-xs text-[#8BA79B]">{key.replace("_sessions", " sessions")}</p>
                                <p className="mt-2 text-xl font-semibold">{valid ? money(forecast.predicted_price) : "Unavailable"}</p>
                                <p className={`mt-2 text-xs ${forecast?.predicted_return_pct >= 0 ? "text-emerald-600" : "text-red-600"}`}>
                                  {valid ? percent(forecast.predicted_return_pct) : "No estimate"}
                                </p>
                                <p className="mt-2 text-[10px] text-[#8BA79B]">Model: {forecast?.model || "—"}</p>
                                <p className="mt-1 text-[10px] text-[#8BA79B]">R²: {number(forecast?.validation_metrics?.r2, 3)}</p>
                              </div>
                            );
                          })}
                        </div>
                      ) : <EmptyState title="Forecasts unavailable" description="No forecast values were returned for this instrument." />}
                      <p className="mt-4 text-[11px] leading-5 text-amber-700">
                        Forecasts are experimental. Probability-up and uncertainty estimates are not available or calibrated in the current response.
                      </p>
                    </Card>

                    <div className="grid gap-6 md:grid-cols-2">
                      <Card title="Research rationale">
                        {idea.reasoning?.length ? (
                          <ul className="space-y-2 text-xs leading-5 text-[#526B61]">
                            {idea.reasoning.map((reason: string, i: number) => <li key={i}>• {reason}</li>)}
                          </ul>
                        ) : <EmptyState title="No rationale returned" description="The decision engine did not provide reasoning for this result." />}
                      </Card>
                      <Card title="Entry conditions & invalidation">
                        <p className="mb-2 text-xs font-semibold text-[#36534A]">Entry conditions</p>
                        <ul className="space-y-2 text-xs leading-5 text-[#526B61]">
                          {(idea.entry_conditions || []).map((v: string, i: number) => <li key={i}>• {v}</li>)}
                        </ul>
                        <p className="mb-2 mt-5 text-xs font-semibold text-[#36534A]">Trade invalidation</p>
                        <ul className="space-y-2 text-xs leading-5 text-[#526B61]">
                          {(idea.trade_invalidation || []).map((v: string, i: number) => <li key={i}>• {v}</li>)}
                        </ul>
                      </Card>
                    </div>
                    <p className="text-[11px] text-[#8BA79B]">Chart history, intraday candles, delivery data and F&O open interest are not exposed by the current analysis API. No mock chart or fabricated values are displayed.</p>
                  </>
                );
              })() : (
                <EmptyState title="No stock selected for analysis" description="Enter a supported NSE symbol above and run analysis to load its technical indicators, risk-controlled trade proposal and available model forecasts." />
              )}
            </div>
          )}

          {screen === "Portfolio & Risk" && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Metric label="Portfolio value" value="Unavailable" icon={Wallet} />
                <Metric label="Gross exposure" value="Unavailable" icon={Activity} />
                <Metric label="Current drawdown" value="Unavailable" icon={TrendingUp} />
                <Metric label="Portfolio VaR" value="Unavailable" icon={ShieldCheck} />
              </div>
              <Card title="Portfolio positions" subtitle="Portfolio persistence and position tracking are not connected yet">
                <EmptyState title="No portfolio data source connected" description="This workspace will show open paper trades, holdings, allocation, realised and unrealised P&L, exposure, drawdown, beta and risk metrics once the portfolio and paper-trading APIs are implemented." />
              </Card>
              <Card title="Risk controls" subtitle="Risk validation from individual analysis proposals is available">
                <div className="flex items-start gap-3 rounded-lg bg-emerald-50 p-4">
                  <ShieldCheck size={20} className="text-emerald-700" />
                  <div>
                    <p className="text-sm font-semibold text-emerald-800">Independent trade risk validation</p>
                    <p className="mt-1 text-xs leading-5 text-emerald-700">The current analysis engine checks proposed trade risk, position weight and reward-to-risk before approving a candidate. Portfolio-level live exposure monitoring is not yet connected.</p>
                  </div>
                </div>
              </Card>
            </div>
          )}

          {screen === "Trade Research" && (
            <div className="space-y-6">
              <Card title="Research a trade idea" subtitle="Run a fresh analysis and inspect the decision engine's proposal">
                <div className="flex flex-col gap-3 sm:flex-row">
                  <StockAutocomplete
  value={analysisQuery}
  onChange={setAnalysisQuery}
  onSelect={setAnalysisSymbol}
  placeholder="Search company name or NSE symbol..."
/>
                  <button onClick={() => runAnalysis()} disabled={loadingAnalysis} className="rounded-lg bg-[#102A27] px-6 py-3 text-sm font-semibold text-white disabled:opacity-50">
                    {loadingAnalysis ? "Researching…" : "Generate research"}
                  </button>
                </div>
              </Card>
              {analysisData ? (
                <div className="grid gap-6 md:grid-cols-2">
                  <Card title={`${titleSymbol(analysisData.symbol)} · Trade proposal`}>
                    <div className="mb-4 flex items-center justify-between">
                      <span className="text-sm font-semibold">{analysisData.decision || "Decision unavailable"}</span>
                      <Status good={analysisData.trade_idea?.risk_validation?.approved}>{analysisData.trade_idea?.risk_validation?.status || "Unverified"}</Status>
                    </div>
                    <div className="space-y-3 text-xs">
                      <div className="flex justify-between"><span className="text-[#71877C]">Direction</span><b>{analysisData.trade_idea?.direction || "—"}</b></div>
                      <div className="flex justify-between"><span className="text-[#71877C]">Entry</span><b>{money(analysisData.trade_idea?.entry_price)}</b></div>
                      <div className="flex justify-between"><span className="text-[#71877C]">Stop loss</span><b>{money(analysisData.trade_idea?.stop_loss)}</b></div>
                      <div className="flex justify-between"><span className="text-[#71877C]">Target 1</span><b>{money(analysisData.trade_idea?.target_1)}</b></div>
                      <div className="flex justify-between"><span className="text-[#71877C]">Quantity</span><b>{analysisData.trade_idea?.quantity ?? "—"}</b></div>
                      <div className="flex justify-between"><span className="text-[#71877C]">Maximum loss</span><b>{money(analysisData.trade_idea?.max_loss)}</b></div>
                    </div>
                  </Card>
                  <Card title="Research notes">
                    <ul className="space-y-3 text-xs leading-5 text-[#526B61]">
                      {(analysisData.trade_idea?.reasoning || []).map((item: string, i: number) => <li key={i}>• {item}</li>)}
                    </ul>
                  </Card>
                </div>
              ) : (
                <EmptyState title="No research report generated" description="Generate a stock analysis to populate this research workspace." />
              )}
              <p className="text-xs text-[#8BA79B]">Research proposals only. STRATIQ does not place orders or execute trades.</p>
            </div>
          )}

          {screen === "Settings" && (
            <div className="space-y-6">
              <Card title="Research defaults" subtitle="These preferences are held in the current browser session">
                <div className="grid gap-5 md:grid-cols-2">
                  <label className="text-xs font-medium text-[#526B61]">
                    Default trading style
                    <select value={style} onChange={(e) => setStyle(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] bg-white px-3 py-3 text-sm">
                      <option value="swing">Swing</option>
                      <option value="intraday">Intraday</option>
                      <option value="positional">Positional</option>
                    </select>
                  </label>
                  <label className="text-xs font-medium text-[#526B61]">
                    Default research capital (₹)
                    <input type="number" value={capital} onChange={(e) => setCapital(e.target.value)} className="mt-2 w-full rounded-lg border border-[#DCE8E1] px-3 py-3 text-sm" />
                  </label>
                </div>
                <button onClick={() => setError("Settings are applied to this session. Persistent user settings are not implemented yet.")} className="mt-5 rounded-lg bg-[#102A27] px-5 py-2.5 text-sm font-semibold text-white">Apply settings</button>
              </Card>
              <Card title="Data provider & system status">
                <div className="space-y-4 text-xs">
                  <div className="flex items-center justify-between border-b border-[#E8F0EB] pb-3"><span className="text-[#71877C]">Backend API</span><Status good={apiStatus === "online"}>{apiStatus}</Status></div>
                  <div className="flex items-center justify-between border-b border-[#E8F0EB] pb-3"><span className="text-[#71877C]">Historical market data</span><span className="font-medium">Yahoo Finance provider</span></div>
                  <div className="flex items-center justify-between border-b border-[#E8F0EB] pb-3"><span className="text-[#71877C]">Data frequency</span><span className="font-medium">Daily historical candles</span></div>
                  <div className="flex items-center justify-between border-b border-[#E8F0EB] pb-3"><span className="text-[#71877C]">Order execution</span><span className="font-medium">Disabled</span></div>
                  <div className="flex items-center justify-between"><span className="text-[#71877C]">Application mode</span><span className="font-medium">Research only</span></div>
                </div>
              </Card>
              <Card title="About STRATIQ">
                <p className="text-lg font-bold tracking-[0.15em] text-[#142C2A]">STRATIQ</p>
                <p className="mt-1 text-xs text-[#71877C]">Quantitative Research Terminal</p>
                <p className="mt-4 text-sm text-[#526B61]">Measure. Model. Decide.</p>
                <p className="mt-3 text-xs leading-5 text-[#8BA79B]">A quantitative research platform for screening, analysing and evaluating NSE stock opportunities. All forecasts are estimates, not guarantees. No investment decision should rely solely on this platform.</p>
              </Card>
            </div>
          )}

          <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#DCE8E1] pt-5 text-[10px] text-[#8BA79B]">
            <span>STRATIQ · Quantitative Research Terminal</span>
            <span>Research only · No order execution · Forecasts are experimental</span>
          </footer>
        </div>
      </main>
    </div>
  );
}
