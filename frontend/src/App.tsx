import { useCallback, useMemo, useRef, useState } from 'react'
import { sendOtp, verifyOtp } from './api/authApi'
import { OtpVerificationStep } from './components/onboarding/OtpVerificationStep'
import { PhoneEntryStep } from './components/onboarding/PhoneEntryStep'
import { StepIndicator } from './components/onboarding/StepIndicator'
import { VerificationSuccessStep } from './components/onboarding/VerificationSuccessStep'
import { VoxFlowLogo } from './components/ui/VoxFlowLogo'
import {
  OTP_LENGTH,
  PHONE_DIGIT_COUNT,
  RESEND_COOLDOWN_SECONDS,
} from './constants/config'
import { DEFAULT_COUNTRY } from './constants/countries'
import { useCountdown } from './hooks/useCountdown'
import { ApiError, type OnboardingStep } from './types/auth'
import type { CountryOption } from './types/country'
import { maskPhoneNumber } from './utils/phone'

const createEmptyDigits = (length: number): string[] =>
  Array.from({ length }, () => '')

export function App() {
  const [step, setStep] = useState<OnboardingStep>('phone')
  const [country, setCountry] = useState<CountryOption>(DEFAULT_COUNTRY)
  const [phoneDigits, setPhoneDigits] = useState<string[]>(() =>
    createEmptyDigits(PHONE_DIGIT_COUNT),
  )
  const [otpDigits, setOtpDigits] = useState<string[]>(() =>
    createEmptyDigits(OTP_LENGTH),
  )
  const [verifiedE164, setVerifiedE164] = useState<string>('')

  const [isSendingOtp, setIsSendingOtp] = useState(false)
  const [isVerifyingOtp, setIsVerifyingOtp] = useState(false)
  const [isResendingOtp, setIsResendingOtp] = useState(false)

  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [infoMessage, setInfoMessage] = useState<string | null>(null)
  const [otpShakeKey, setOtpShakeKey] = useState(0)

  const requestInFlightRef = useRef(false)
  const cooldown = useCountdown(0)

  const maskedPhone = useMemo(
    () =>
      verifiedE164
        ? maskPhoneNumber(verifiedE164, country.dialCode)
        : `${country.dialCode} ••••• •••••`,
    [verifiedE164, country.dialCode],
  )

  const handleCountryChange = useCallback((nextCountry: CountryOption) => {
    setCountry(nextCountry)
    setErrorMessage(null)
  }, [])

  const handlePhoneDigitsChange = useCallback((nextDigits: string[]) => {
    setPhoneDigits(nextDigits)
    setErrorMessage(null)
  }, [])

  const handleOtpDigitsChange = useCallback((nextDigits: string[]) => {
    setOtpDigits(nextDigits)
    setErrorMessage(null)
    setInfoMessage(null)
  }, [])

  const handleSendOtp = useCallback(
    async (e164PhoneNumber: string) => {
      if (requestInFlightRef.current) return
      requestInFlightRef.current = true
      setIsSendingOtp(true)
      setErrorMessage(null)
      setInfoMessage(null)

      try {
        await sendOtp(e164PhoneNumber)
        setVerifiedE164(e164PhoneNumber)
        setOtpDigits(createEmptyDigits(OTP_LENGTH))
        cooldown.start(RESEND_COOLDOWN_SECONDS)
        setStep('otp')
      } catch (error) {
        const message =
          error instanceof ApiError
            ? error.message
            : 'Unable to send OTP right now. Please try again.'
        setErrorMessage(message)
      } finally {
        requestInFlightRef.current = false
        setIsSendingOtp(false)
      }
    },
    [cooldown],
  )

  const handleVerifyOtp = useCallback(
    async (code: string) => {
      if (requestInFlightRef.current || !verifiedE164) return
      requestInFlightRef.current = true
      setIsVerifyingOtp(true)
      setErrorMessage(null)
      setInfoMessage(null)

      try {
        const result = await verifyOtp(verifiedE164, code)
        if (result.verified) {
          cooldown.reset()
          setStep('complete')
        } else {
          setErrorMessage(result.message || 'Invalid OTP.')
          setOtpShakeKey((prev) => prev + 1)
        }
      } catch (error) {
        const message =
          error instanceof ApiError
            ? error.message
            : 'Unable to verify OTP right now. Please try again.'
        setErrorMessage(message)
        setOtpShakeKey((prev) => prev + 1)
      } finally {
        requestInFlightRef.current = false
        setIsVerifyingOtp(false)
      }
    },
    [verifiedE164, cooldown],
  )

  const handleResendOtp = useCallback(async () => {
    if (requestInFlightRef.current || cooldown.isActive || !verifiedE164) {
      return
    }
    requestInFlightRef.current = true
    setIsResendingOtp(true)
    setErrorMessage(null)
    setInfoMessage(null)

    try {
      await sendOtp(verifiedE164)
      setOtpDigits(createEmptyDigits(OTP_LENGTH))
      cooldown.start(RESEND_COOLDOWN_SECONDS)
      setInfoMessage('A new verification code has been sent.')
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : 'Unable to resend OTP right now. Please try again.'
      setErrorMessage(message)
    } finally {
      requestInFlightRef.current = false
      setIsResendingOtp(false)
    }
  }, [cooldown, verifiedE164])

  const handleChangePhone = useCallback(() => {
    if (requestInFlightRef.current) return
    setErrorMessage(null)
    setInfoMessage(null)
    setOtpDigits(createEmptyDigits(OTP_LENGTH))
    cooldown.reset()
    setStep('phone')
  }, [cooldown])

  return (
    <div className="relative flex min-h-svh flex-col items-center justify-center overflow-hidden bg-[#07090f] px-4 py-8 sm:px-6">
      {/* Subtle ambient background glows */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 left-1/2 h-[420px] w-[720px] -translate-x-1/2 rounded-full bg-indigo-600/15 blur-[120px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-48 left-1/2 h-[360px] w-[620px] -translate-x-1/2 rounded-full bg-teal-500/10 blur-[120px]"
      />

      <main className="relative z-10 w-full max-w-[460px]">
        <div className="mb-6 flex justify-center">
          <VoxFlowLogo />
        </div>

        <section
          aria-label="Phone verification"
          className="rounded-2xl border border-white/[0.09] bg-[#0d121f]/90 p-5 shadow-[0_24px_64px_-16px_rgba(0,0,0,0.75),0_1px_0_0_rgba(255,255,255,0.06)_inset] backdrop-blur-xl sm:p-7"
        >
          <div className="mb-6 border-b border-white/[0.07] pb-5">
            <StepIndicator currentStep={step} />
          </div>

          {step === 'phone' && (
            <PhoneEntryStep
              country={country}
              digits={phoneDigits}
              isLoading={isSendingOtp}
              errorMessage={errorMessage}
              onCountryChange={handleCountryChange}
              onDigitsChange={handlePhoneDigitsChange}
              onSubmit={handleSendOtp}
            />
          )}

          {step === 'otp' && (
            <OtpVerificationStep
              maskedPhone={maskedPhone}
              otpDigits={otpDigits}
              cooldownSeconds={cooldown.secondsLeft}
              isVerifying={isVerifyingOtp}
              isResending={isResendingOtp}
              errorMessage={errorMessage}
              infoMessage={infoMessage}
              shakeKey={otpShakeKey}
              onOtpDigitsChange={handleOtpDigitsChange}
              onVerify={handleVerifyOtp}
              onResend={handleResendOtp}
              onChangePhone={handleChangePhone}
            />
          )}

          {step === 'complete' && (
            <VerificationSuccessStep maskedPhone={maskedPhone} />
          )}
        </section>

        <footer className="mt-5 text-center text-xs text-slate-500">
          Real-time telephony voice AI powered by VoxFlow
        </footer>
      </main>
    </div>
  )
}

export default App
