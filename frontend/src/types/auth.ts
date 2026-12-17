export type OnboardingStep = 'phone' | 'otp' | 'complete'

export interface SendOtpRequest {
  phoneNumber: string
}

export interface SendOtpResponse {
  success: true
  message: string
  verificationId: string
  status: string
}

export interface VerifyOtpRequest {
  phoneNumber: string
  code: string
}

export interface VerifyOtpResponse {
  success: true
  verified: true
  message: string
}

export interface ApiErrorPayload {
  success: false
  verified?: false
  message?: string
}

export type ApiErrorCode =
  | 'INVALID_INPUT'
  | 'INVALID_OTP'
  | 'EXPIRED_OTP'
  | 'RATE_LIMITED'
  | 'SERVER_ERROR'
  | 'NETWORK_ERROR'
  | 'TIMEOUT'

export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly status?: number

  constructor(message: string, code: ApiErrorCode, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}
