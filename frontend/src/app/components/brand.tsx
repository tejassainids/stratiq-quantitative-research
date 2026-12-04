
export default function Brand() {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#102A27] shadow-sm">
        <svg viewBox="0 0 48 48" className="h-8 w-8" fill="none">
          <path
            d="M7 34L17 24L24 29L40 12"
            stroke="#55D6A0"
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M30 12H40V22"
            stroke="#55D6A0"
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M7 40H41"
            stroke="#8BA79B"
            strokeWidth="1.5"
            strokeLinecap="round"
          />
        </svg>
      </div>
      <div>
        <div className="text-[21px] font-extrabold tracking-[0.13em] text-[#142C2A]">
          STRATIQ
        </div>
        <div className="text-[9px] font-semibold tracking-[0.18em] text-slate-400">
          NSE RESEARCH TERMINAL
        </div>
      </div>
    </div>
  );
}
