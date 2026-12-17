import { ArrowRight, Phone } from 'lucide-react'
import { useMemo, type FormEvent } from 'react'
import { PHONE_DIGIT_COUNT } from '../../constants/config'
import { COUNTRY_OPTIONS } from '../../constants/countries'
import type { CountryOption } from '../../types/country'
import {
  extractPastedPhoneDigits,
  validatePhoneDigits,
} from '../../utils/phone'
import { Button } from '../ui/Button'
import { CountrySelector } from '../ui/CountrySelector'
import { DigitInputGroup } from '../ui/DigitInputGroup'
import { StatusBanner } from '../ui/StatusBanner'

interface PhoneEntryStepProps {
  country: CountryOption
  digits: string[]
  isLoading: boolean
  errorMessage: string | null
  onCountryChange: (country: CountryOption) => void
  onDigitsChange: (digits: string[]) => void
  onSubmit: (e164PhoneNumber: string) => void
}

export function PhoneEntryStep({
  country,
  digits,
  isLoading,
  errorMessage,
  onCountryChange,
  onDigitsChange,
  onSubmit,
}: PhoneEntryStepProps) {
  const validation = useMemo(
    () => validatePhoneDigits(digits, country),
    [digits, country],
  )

  const handlePasteText = (rawText: string, startIndex: number) => {
    const extracted = extractPastedPhoneDigits(
      rawText,
      country,
      COUNTRY_OPTIONS,
    )

    if (extracted.matchedCountry) {
      onCountryChange(extracted.matchedCountry)
    }

    if (!extracted.digits) return

    const effectiveStart =
      extracted.digits.length >= PHONE_DIGIT_COUNT ? 0 : startIndex
    const next = [...digits]
    extracted.digits
      .slice(0, PHONE_DIGIT_COUNT - effectiveStart)
      .split('')
      .forEach((char, offset) => {
        next[effectiveStart + offset] = char
      })

    onDigitsChange(next)
  }

  const handleFormSubmit = (event?: FormEvent) => {
    event?.preventDefault()
    if (!validation.isValid || !validation.e164 || isLoading) return
    onSubmit(validation.e164)
  }

  const displayedError = errorMessage ?? validation.errorMessage

  return (
    <form
      onSubmit={handleFormSubmit}
      noValidate
      className="animate-step-enter space-y-5"
    >
      <div className="space-y-1.5">
        <div className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-300">
          <Phone className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Voice Agent Callback</span>
        </div>
        <h1 className="text-xl font-semibold tracking-[-0.025em] text-white sm:text-2xl">
          Verify your mobile number
        </h1>
        <p className="text-sm leading-relaxed text-slate-400">
          Enter your phone number to receive a verification code before our AI
          voice agent calls you.
        </p>
      </div>

      <div className="space-y-3.5">
        <div className="space-y-1.5">
          <label className="block text-xs font-medium text-slate-300">
            Country / Region
          </label>
          <CountrySelector
            countries={COUNTRY_OPTIONS}
            selected={country}
            onSelect={onCountryChange}
            disabled={isLoading}
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <label className="block text-xs font-medium text-slate-300">
              Mobile Number
            </label>
            <span className="font-mono text-[11px] text-slate-500">
              {digits.filter(Boolean).length}/{PHONE_DIGIT_COUNT} digits
            </span>
          </div>

          <DigitInputGroup
            length={PHONE_DIGIT_COUNT}
            values={digits}
            onChange={onDigitsChange}
            onPasteText={handlePasteText}
            onSubmit={() => handleFormSubmit()}
            label="10-digit mobile number"
            itemLabelPrefix="Mobile number digit"
            autoComplete="tel-national"
            autoFocusFirst
            disabled={isLoading}
            hasError={Boolean(displayedError)}
            groupGapAfter={5}
            size="compact"
          />
        </div>
      </div>

      {displayedError && <StatusBanner tone="error" message={displayedError} />}

      <Button
        type="submit"
        variant="primary"
        isLoading={isLoading}
        loadingText="Sending OTP..."
        disabled={!validation.isValid}
        className="w-full"
      >
        <span>Send OTP</span>
        <ArrowRight className="h-4 w-4" aria-hidden="true" />
      </Button>
    </form>
  )
}
