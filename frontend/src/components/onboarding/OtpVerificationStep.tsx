import { ArrowLeft, RefreshCw, ShieldCheck } from 'lucide-react'
import type { FormEvent } from 'react'
import { OTP_LENGTH } from '../../constants/config'
import { Button } from '../ui/Button'
import { DigitInputGroup } from '../ui/DigitInputGroup'
import { StatusBanner } from '../ui/StatusBanner'

interface OtpVerificationStepProps {
  maskedPhone: string
  otpDigits: string[]
  cooldownSeconds: number
  isVerifying: boolean
  isResending: boolean
  errorMessage: string | null
  infoMessage: string | null
  shakeKey: number
  onOtpDigitsChange: (digits: string[]) => void
  onVerify: (code: string) => void
  onResend: () => void
  onChangePhone: () => void
}

export function OtpVerificationStep({
  maskedPhone,
  otpDigits,
  cooldownSeconds,
  isVerifying,
  isResending,
  errorMessage,
  infoMessage,
  shakeKey,
  onOtpDigitsChange,
  onVerify,
  onResend,
  onChangePhone,
}: OtpVerificationStepProps) {
  const joinedCode = otpDigits.join('')
  const isComplete =
    otpDigits.length === OTP_LENGTH &&
    otpDigits.every((digit) => /^\d$/.test(digit))
  const isBusy = isVerifying || isResending

  const handleFormSubmit = (event?: FormEvent) => {
    event?.preventDefault()
    if (!isComplete || isBusy) return
    onVerify(joinedCode)
  }

  return (
    <form
      onSubmit={handleFormSubmit}
      noValidate
      className="animate-step-enter space-y-5"
    >
      <div className="space-y-1.5">
        <div className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-300">
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          <span>SMS Verification</span>
        </div>
        <h1 className="text-xl font-semibold tracking-[-0.025em] text-white sm:text-2xl">
          Enter verification code
        </h1>
        <p className="text-sm leading-relaxed text-slate-400">
          We sent a {OTP_LENGTH}-digit code to{' '}
          <span className="font-mono font-medium text-slate-200">
            {maskedPhone}
          </span>
          .
        </p>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label className="block text-xs font-medium text-slate-300">
            One-Time Password
          </label>
          <button
            type="button"
            disabled={isBusy}
            onClick={onChangePhone}
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium text-indigo-300 transition-colors hover:text-indigo-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/80 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <ArrowLeft className="h-3 w-3" aria-hidden="true" />
            <span>Change number</span>
          </button>
        </div>

        <DigitInputGroup
          length={OTP_LENGTH}
          values={otpDigits}
          onChange={onOtpDigitsChange}
          onSubmit={() => handleFormSubmit()}
          label={`${OTP_LENGTH}-digit verification code`}
          itemLabelPrefix="OTP digit"
          autoComplete="one-time-code"
          autoFocusFirst
          disabled={isBusy}
          hasError={Boolean(errorMessage)}
          shakeKey={shakeKey}
          groupGapAfter={OTP_LENGTH === 6 ? 3 : undefined}
          size="comfortable"
        />
      </div>

      {errorMessage && <StatusBanner tone="error" message={errorMessage} />}
      {!errorMessage && infoMessage && (
        <StatusBanner tone="info" message={infoMessage} />
      )}

      <div className="space-y-3">
        <Button
          type="submit"
          variant="primary"
          isLoading={isVerifying}
          loadingText="Verifying..."
          disabled={!isComplete || isResending}
          className="w-full"
        >
          Verify OTP
        </Button>

        <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] px-3.5 py-2.5 text-xs">
          <span className="text-slate-400">Didn&apos;t receive the code?</span>
          {cooldownSeconds > 0 ? (
            <span
              aria-live="polite"
              className="font-mono font-medium tabular-nums text-slate-400"
            >
              Resend in {cooldownSeconds}s
            </span>
          ) : (
            <button
              type="button"
              disabled={isBusy}
              onClick={onResend}
              className="inline-flex items-center gap-1.5 rounded-md px-1.5 py-0.5 font-medium text-indigo-300 transition-colors hover:text-indigo-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/80 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3 w-3 ${isResending ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              <span>{isResending ? 'Resending...' : 'Resend OTP'}</span>
            </button>
          )}
        </div>
      </div>
    </form>
  )
}
