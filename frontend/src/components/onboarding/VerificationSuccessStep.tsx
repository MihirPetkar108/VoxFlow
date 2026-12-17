import { PhoneCall } from 'lucide-react'

interface VerificationSuccessStepProps {
  maskedPhone: string
}

export function VerificationSuccessStep({
  maskedPhone,
}: VerificationSuccessStepProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="animate-step-enter flex flex-col items-center py-3 text-center"
    >
      <div className="relative mb-6 flex h-20 w-20 items-center justify-center">
        <div
          aria-hidden="true"
          className="animate-gentle-pulse absolute inset-0 rounded-full bg-emerald-500/20 blur-md"
        />
        <svg
          viewBox="0 0 52 52"
          className="relative h-16 w-16"
          fill="none"
          aria-hidden="true"
        >
          <circle
            cx="26"
            cy="26"
            r="24"
            className="animate-check-circle stroke-emerald-400"
            strokeWidth="2.5"
            fill="rgba(16, 185, 129, 0.1)"
          />
          <path
            d="M15.5 26.5L22.5 33.5L36.5 19"
            className="animate-check-mark stroke-emerald-300"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>

      <h1 className="text-2xl font-semibold tracking-[-0.025em] text-white">
        You’re all set!
      </h1>

      <p className="mt-2.5 max-w-sm text-sm leading-relaxed text-slate-300">
        Your phone number has been successfully verified. You will receive a
        call from our AI voice agent shortly.
      </p>

      <p className="mt-3 text-sm font-semibold text-emerald-300">
        Keep your phone nearby.
      </p>

      <div className="mt-6 flex w-full items-center justify-between rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] px-4 py-3 text-left text-xs">
        <div className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-300">
            <PhoneCall className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <div>
            <p className="font-medium text-slate-100">Incoming AI Call</p>
            <p className="font-mono text-[11px] text-slate-400">
              {maskedPhone}
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          Verified
        </span>
      </div>
    </div>
  )
}
