
"use client";

import { useMemo, useRef, useEffect, useState } from "react";
import { Search, TrendingUp } from "lucide-react";
import { nseStocks } from "../lib/nse-stocks";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSelect?: (symbol: string) => void;
  placeholder?: string;
};

export default function StockAutocomplete({
  value,
  onChange,
  onSelect,
  placeholder = "Search company name or NSE symbol...",
}: Props) {
  const [open, setOpen] = useState(false);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        wrapperRef.current &&
        !wrapperRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const matches = useMemo(() => {
    const query = value.trim().toLowerCase();
    if (!query) return [];

    return nseStocks
      .filter((stock) => {
        const name = stock.name.toLowerCase();
        const symbol = stock.symbol.replace(/\.NS$/i, "").toLowerCase();
        const sector = stock.sector.toLowerCase();

        return (
          name.includes(query) ||
          symbol.includes(query) ||
          sector.includes(query)
        );
      })
      .slice(0, 8);
  }, [value]);

  function selectStock(symbol: string) {
    onSelect?.(symbol);
    onChange("");
    setOpen(false);
  }

  return (
    <div ref={wrapperRef} className="relative w-full">
      <div className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white px-4 py-3 focus-within:border-emerald-600 focus-within:ring-4 focus-within:ring-emerald-500/10">
        <Search size={17} className="shrink-0 text-gray-400" />

        <input
          value={value}
          onChange={(event) => {
            onChange(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === "Escape") setOpen(false);

            if (event.key === "Enter" && matches.length > 0) {
              event.preventDefault();
              selectStock(matches[0].symbol);
            }
          }}
          placeholder={placeholder}
          autoComplete="off"
          className="w-full bg-transparent text-sm text-gray-800 outline-none placeholder:text-gray-400"
        />

        <span className="rounded-md bg-gray-100 px-2 py-1 text-[10px] font-semibold text-gray-500">
          NSE
        </span>
      </div>

      {open && value.trim() && (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 max-h-80 overflow-y-auto rounded-xl border border-gray-200 bg-white shadow-xl">
          {matches.length > 0 ? (
            <>
              <div className="border-b border-gray-100 px-4 py-2">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-gray-400">
                  Matching NSE stocks
                </span>
              </div>

              {matches.map((stock) => (
                <button
                  key={stock.symbol}
                  type="button"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => selectStock(stock.symbol)}
                  className="flex w-full items-center gap-3 border-b border-gray-50 px-4 py-3 text-left last:border-0 hover:bg-emerald-50"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                    <TrendingUp size={16} />
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-gray-800">
                      {stock.name}
                    </p>
                    <p className="text-[11px] text-gray-400">
                      {stock.symbol.replace(/\.NS$/i, "")} · {stock.sector}
                    </p>
                  </div>

                  <span className="text-[10px] font-semibold text-emerald-700">
                    NSE
                  </span>
                </button>
              ))}
            </>
          ) : (
            <p className="px-4 py-5 text-center text-xs text-gray-500">
              No matching stocks found
            </p>
          )}
        </div>
      )}
    </div>
  );
}
