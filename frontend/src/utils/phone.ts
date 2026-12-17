import { parsePhoneNumberFromString } from 'libphonenumber-js'
import { PHONE_DIGIT_COUNT } from '../constants/config'
import type { CountryOption } from '../types/country'

export interface PhoneValidationResult {
  isValid: boolean
  isComplete: boolean
  e164: string | null
  errorMessage: string | null
}

/**
 * Validates the 10-digit national number against the selected country using libphonenumber-js,
 * matching the backend normalization rules.
 */
export const validatePhoneDigits = (
  digits: string[],
  country: CountryOption,
): PhoneValidationResult => {
  const joined = digits.join('')
  const isComplete =
    digits.length === PHONE_DIGIT_COUNT &&
    digits.every((digit) => /^\d$/.test(digit))

  if (!isComplete) {
    return {
      isValid: false,
      isComplete: false,
      e164: null,
      errorMessage: null,
    }
  }

  const candidate = `${country.dialCode}${joined}`
  const parsed = parsePhoneNumberFromString(candidate, {
    defaultCountry: country.code,
    extract: false,
  })

  if (!parsed || !parsed.isValid()) {
    return {
      isValid: false,
      isComplete: true,
      e164: null,
      errorMessage: `Enter a valid ${PHONE_DIGIT_COUNT}-digit mobile number for ${country.name} (${country.dialCode}).`,
    }
  }

  return {
    isValid: true,
    isComplete: true,
    e164: parsed.number,
    errorMessage: null,
  }
}

/**
 * Masks an E.164 phone number while preserving the country dial code and last 4 digits.
 */
export const maskPhoneNumber = (e164: string, dialCode: string): string => {
  const cleanDial = dialCode.startsWith('+') ? dialCode : `+${dialCode}`
  const national = e164.startsWith(cleanDial)
    ? e164.slice(cleanDial.length)
    : e164.replace(/^\+/, '')

  if (national.length <= 4) {
    return `${cleanDial} ${national}`
  }

  const visibleTail = national.slice(-4)
  const hiddenCount = national.length - 4
  const maskedPart = '•'.repeat(Math.max(hiddenCount, 4))

  return `${cleanDial} ${maskedPart.slice(0, 5)} •${visibleTail}`
}

export interface PastedPhoneResult {
  digits: string
  matchedCountry?: CountryOption
}

/**
 * Extracts national digits from a pasted phone string (supports E.164, leading 0, or formatted text).
 */
export const extractPastedPhoneDigits = (
  rawText: string,
  currentCountry: CountryOption,
  countries: CountryOption[],
): PastedPhoneResult => {
  const trimmed = rawText.trim()

  if (trimmed.startsWith('+') || trimmed.startsWith('00')) {
    const normalized = trimmed.startsWith('00')
      ? `+${trimmed.slice(2)}`
      : trimmed
    const parsed = parsePhoneNumberFromString(normalized, { extract: true })

    if (parsed?.nationalNumber) {
      const matchedCountry = countries.find(
        (country) =>
          country.code === parsed.country ||
          country.dialCode === `+${parsed.countryCallingCode}`,
      )

      return {
        digits: parsed.nationalNumber.slice(-PHONE_DIGIT_COUNT),
        matchedCountry,
      }
    }
  }

  const onlyDigits = trimmed.replace(/\D/g, '')
  const currentDialDigits = currentCountry.dialCode.replace(/\D/g, '')

  if (
    onlyDigits.length === currentDialDigits.length + PHONE_DIGIT_COUNT &&
    onlyDigits.startsWith(currentDialDigits)
  ) {
    return { digits: onlyDigits.slice(currentDialDigits.length) }
  }

  if (onlyDigits.length === PHONE_DIGIT_COUNT + 1 && onlyDigits.startsWith('0')) {
    return { digits: onlyDigits.slice(1) }
  }

  return { digits: onlyDigits.slice(0, PHONE_DIGIT_COUNT) }
}
