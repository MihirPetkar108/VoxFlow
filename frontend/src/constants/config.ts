const parsePositiveInt = (rawValue: string | undefined, fallback: number): number => {
  if (!rawValue) return fallback
  const parsed = Number.parseInt(rawValue, 10)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback
}

export const PHONE_DIGIT_COUNT = 10
export const OTP_LENGTH = parsePositiveInt(import.meta.env.VITE_OTP_LENGTH, 6)
export const RESEND_COOLDOWN_SECONDS = 30
export const API_REQUEST_TIMEOUT_MS = 15000
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || 'http://localhost:3000'
