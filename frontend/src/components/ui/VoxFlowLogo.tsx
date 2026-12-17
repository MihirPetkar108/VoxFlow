export function VoxFlowLogo() {
  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-white/15 bg-gradient-to-br from-indigo-500/20 via-slate-900 to-teal-400/15 shadow-[0_0_24px_-6px_rgba(99,102,241,0.55)]"
        aria-hidden="true"
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none">
          <path
            d="M4 12V12.01M8 8.5V15.5M12 5.5V18.5M16 8.5V15.5M20 12V12.01"
            stroke="url(#voxflow-mark-gradient)"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <defs>
            <linearGradient
              id="voxflow-mark-gradient"
              x1="4"
              y1="6"
              x2="20"
              y2="18"
              gradientUnits="userSpaceOnUse"
            >
              <stop stopColor="#A5B4FC" />
              <stop offset="0.55" stopColor="#38BDF8" />
              <stop offset="1" stopColor="#2DD4BF" />
            </linearGradient>
          </defs>
        </svg>
      </div>
      <div className="flex items-center gap-2">
        <span className="text-lg font-semibold tracking-[-0.03em] text-white">
          VoxFlow
        </span>
        <span className="rounded-full border border-indigo-400/20 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-indigo-300">
          Voice AI
        </span>
      </div>
    </div>
  )
}
