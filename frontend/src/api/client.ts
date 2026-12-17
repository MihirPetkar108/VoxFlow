import { API_BASE_URL, API_REQUEST_TIMEOUT_MS } from '../constants/config'
import { ApiError, type ApiErrorCode, type ApiErrorPayload } from '../types/auth'

const AUTH_ROUTE_PREFIX = '/api/auth'

/**
 * Builds the complete auth API endpoint URL from VITE_API_BASE_URL.
 */
export const buildAuthEndpointUrl = (endpointPath: string): string => {
  const base = API_BASE_URL.replace(/\/+$/, '')
  const normalizedPath = endpointPath.startsWith('/')
    ? endpointPath
    : `/${endpointPath}`

  if (base.endsWith(AUTH_ROUTE_PREFIX)) {
    return `${base}${normalizedPath}`
  }

  return `${base}${AUTH_ROUTE_PREFIX}${normalizedPath}`
}

const mapHttpErrorCode = (status: number, message: string): ApiErrorCode => {
  if (status === 429) return 'RATE_LIMITED'
  if (status >= 500) return 'SERVER_ERROR'

  const lower = message.toLowerCase()
  if (lower.includes('expired') || lower.includes('no longer available')) {
    return 'EXPIRED_OTP'
  }
  if (lower.includes('invalid otp') || lower.includes('6-digit otp')) {
    return 'INVALID_OTP'
  }

  return 'INVALID_INPUT'
}

const defaultErrorMessage = (status: number): string => {
  if (status === 429) {
    return 'Too many requests. Please wait a moment and try again.'
  }
  if (status >= 500) {
    return 'Something went wrong on our end. Please try again shortly.'
  }
  return 'The request could not be completed. Please check your input.'
}

export const postJson = async <TResponse, TBody extends object>(
  url: string,
  body: TBody,
): Promise<TResponse> => {
  const controller = new AbortController()
  const timeoutId = window.setTimeout(
    () => controller.abort(),
    API_REQUEST_TIMEOUT_MS,
  )

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    })

    let payload: (TResponse & Partial<ApiErrorPayload>) | null = null
    try {
      payload = (await response.json()) as TResponse & Partial<ApiErrorPayload>
    } catch {
      payload = null
    }

    if (!response.ok || payload?.success === false) {
      const serverMessage =
        typeof payload?.message === 'string' && payload.message.trim().length > 0
          ? payload.message.trim()
          : defaultErrorMessage(response.status)

      throw new ApiError(
        serverMessage,
        mapHttpErrorCode(response.status, serverMessage),
        response.status,
      )
    }

    if (!payload) {
      throw new ApiError(
        'Unexpected empty response from server.',
        'SERVER_ERROR',
        response.status,
      )
    }

    return payload
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }

    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(
        'The request timed out. Please check your connection and try again.',
        'TIMEOUT',
      )
    }

    throw new ApiError(
      'Unable to reach the server. Please check your network connection and try again.',
      'NETWORK_ERROR',
    )
  } finally {
    window.clearTimeout(timeoutId)
  }
}
