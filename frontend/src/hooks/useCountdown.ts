import { useCallback, useEffect, useRef, useState } from 'react'

export interface UseCountdownResult {
  secondsLeft: number
  isActive: boolean
  start: (durationSeconds: number) => void
  reset: () => void
}

/**
 * Timestamp-backed countdown hook that stays accurate even if the browser tab is backgrounded.
 */
export const useCountdown = (initialSeconds = 0): UseCountdownResult => {
  const [secondsLeft, setSecondsLeft] = useState(initialSeconds)
  const targetTimeRef = useRef<number | null>(null)

  const start = useCallback((durationSeconds: number) => {
    if (durationSeconds <= 0) {
      targetTimeRef.current = null
      setSecondsLeft(0)
      return
    }
    targetTimeRef.current = Date.now() + durationSeconds * 1000
    setSecondsLeft(durationSeconds)
  }, [])

  const reset = useCallback(() => {
    targetTimeRef.current = null
    setSecondsLeft(0)
  }, [])

  useEffect(() => {
    if (secondsLeft <= 0) {
      return
    }

    if (targetTimeRef.current === null) {
      targetTimeRef.current = Date.now() + secondsLeft * 1000
    }

    const tick = () => {
      if (targetTimeRef.current === null) return
      const remaining = Math.max(
        0,
        Math.ceil((targetTimeRef.current - Date.now()) / 1000),
      )
      setSecondsLeft(remaining)
      if (remaining <= 0) {
        targetTimeRef.current = null
      }
    }

    const intervalId = window.setInterval(tick, 250)
    return () => window.clearInterval(intervalId)
  }, [secondsLeft])

  return {
    secondsLeft,
    isActive: secondsLeft > 0,
    start,
    reset,
  }
}
