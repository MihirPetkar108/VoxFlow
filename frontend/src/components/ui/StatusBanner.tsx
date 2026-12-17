import { AlertCircle, CheckCircle2, Info } from 'lucide-react'

type BannerTone = 'error' | 'info' | 'success'

interface StatusBannerProps {
  tone?: BannerTone
  message: string
}

const TONE_STYLES: Record<BannerTone, string> = {
  error: 'border-rose-500/25 bg-rose-500/10 text-rose-200',
  info: 'border-indigo-400/25 bg-indigo-500/10 text-indigo-200',
  success: 'border-emerald-500/25 bg-emerald-500/10 text-emerald-200',
}

export function StatusBanner({ tone = 'error', message }: StatusBannerProps) {
  const Icon =
    tone === 'error' ? AlertCircle : tone === 'success' ? CheckCircle2 : Info

  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      aria-live={tone === 'error' ? 'assertive' : 'polite'}
      className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-left text-xs leading-relaxed sm:text-[13px] ${TONE_STYLES[tone]}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </div>
  )
}
