import { buildAuthEndpointUrl, postJson } from './client'
import type {
  SendOtpRequest,
  SendOtpResponse,
  VerifyOtpRequest,
  VerifyOtpResponse,
} from '../types/auth'

const SEND_OTP_URL = buildAuthEndpointUrl('/otp/send')
const VERIFY_OTP_URL = buildAuthEndpointUrl('/otp/verify')

/**
 * Initiates SMS OTP delivery for an E.164 formatted phone number.
 */
export const sendOtp = async (phoneNumber: string): Promise<SendOtpResponse> => {
  const payload: SendOtpRequest = { phoneNumber }
  return postJson<SendOtpResponse, SendOtpRequest>(SEND_OTP_URL, payload)
}

/**
 * Verifies the user-entered OTP code for the given E.164 phone number.
 */
export const verifyOtp = async (
  phoneNumber: string,
  code: string,
): Promise<VerifyOtpResponse> => {
  const payload: VerifyOtpRequest = { phoneNumber, code }
  return postJson<VerifyOtpResponse, VerifyOtpRequest>(VERIFY_OTP_URL, payload)
}
