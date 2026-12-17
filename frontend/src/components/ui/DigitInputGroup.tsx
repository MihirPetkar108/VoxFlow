import {
  useEffect,
  useRef,
  type ChangeEvent,
  type ClipboardEvent,
  type KeyboardEvent,
} from 'react'

interface DigitInputGroupProps {
  length: number
  values: string[]
  onChange: (nextValues: string[]) => void
  onPasteText?: (rawText: string, startIndex: number) => void
  onSubmit?: () => void
  label: string
  itemLabelPrefix: string
  autoComplete?: string
  autoFocusFirst?: boolean
  disabled?: boolean
  hasError?: boolean
  shakeKey?: number
  groupGapAfter?: number
  size?: 'compact' | 'comfortable'
}

export function DigitInputGroup({
  length,
  values,
  onChange,
  onPasteText,
  onSubmit,
  label,
  itemLabelPrefix,
  autoComplete,
  autoFocusFirst = false,
  disabled = false,
  hasError = false,
  shakeKey = 0,
  groupGapAfter,
  size = 'comfortable',
}: DigitInputGroupProps) {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([])
  const groupRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (shakeKey <= 0 || !groupRef.current) return
    const element = groupRef.current
    element.classList.remove('animate-digit-shake')
    void element.offsetWidth
    element.classList.add('animate-digit-shake')
    const timer = window.setTimeout(() => {
      element.classList.remove('animate-digit-shake')
    }, 360)
    return () => window.clearTimeout(timer)
  }, [shakeKey])

  useEffect(() => {
    if (autoFocusFirst && !disabled) {
      const frame = window.requestAnimationFrame(() => {
        inputRefs.current[0]?.focus()
      })
      return () => window.cancelAnimationFrame(frame)
    }
  }, [autoFocusFirst, disabled])

  const focusBox = (index: number) => {
    const clamped = Math.max(0, Math.min(length - 1, index))
    const target = inputRefs.current[clamped]
    if (target) {
      target.focus()
      target.select()
    }
  }

  const handleChange = (index: number, event: ChangeEvent<HTMLInputElement>) => {
    if (disabled) return

    const digits = event.target.value.replace(/\D/g, '')
    if (!digits) {
      const next = [...values]
      next[index] = ''
      onChange(next)
      return
    }

    // Handle multi-digit input (e.g., iOS/Android SMS autofill or fast typing)
    if (digits.length > 1) {
      if (onPasteText && index === 0 && digits.length >= length) {
        onPasteText(digits, index)
        return
      }

      const next = [...values]
      const chars = digits.slice(0, length - index).split('')
      chars.forEach((char, offset) => {
        next[index + offset] = char
      })
      onChange(next)
      const nextFocusIndex = Math.min(length - 1, index + chars.length)
      focusBox(nextFocusIndex)
      return
    }

    const next = [...values]
    next[index] = digits
    onChange(next)

    if (index < length - 1) {
      focusBox(index + 1)
    }
  }

  const handleKeyDown = (
    index: number,
    event: KeyboardEvent<HTMLInputElement>,
  ) => {
    if (disabled) return

    switch (event.key) {
      case 'Backspace': {
        event.preventDefault()
        const next = [...values]
        if (next[index]) {
          next[index] = ''
          onChange(next)
        } else if (index > 0) {
          next[index - 1] = ''
          onChange(next)
          focusBox(index - 1)
        }
        break
      }
      case 'Delete': {
        event.preventDefault()
        if (values[index]) {
          const next = [...values]
          next[index] = ''
          onChange(next)
        }
        break
      }
      case 'ArrowLeft': {
        event.preventDefault()
        if (index > 0) focusBox(index - 1)
        break
      }
      case 'ArrowRight': {
        event.preventDefault()
        if (index < length - 1) focusBox(index + 1)
        break
      }
      case 'Home': {
        event.preventDefault()
        focusBox(0)
        break
      }
      case 'End': {
        event.preventDefault()
        focusBox(length - 1)
        break
      }
      case 'Enter': {
        if (onSubmit) {
          event.preventDefault()
          onSubmit()
        }
        break
      }
    }
  }

  const handlePaste = (
    index: number,
    event: ClipboardEvent<HTMLInputElement>,
  ) => {
    if (disabled) return
    event.preventDefault()

    const rawText = event.clipboardData.getData('text')
    if (!rawText) return

    if (onPasteText) {
      onPasteText(rawText, index)
      const pastedDigits = rawText.replace(/\D/g, '')
      const targetIndex =
        pastedDigits.length >= length
          ? length - 1
          : Math.min(length - 1, index + pastedDigits.length)
      window.requestAnimationFrame(() => focusBox(targetIndex))
      return
    }

    const digits = rawText.replace(/\D/g, '')
    if (!digits) return

    const startIndex = digits.length >= length ? 0 : index
    const next = [...values]
    const chars = digits.slice(0, length - startIndex).split('')
    chars.forEach((char, offset) => {
      next[startIndex + offset] = char
    })
    onChange(next)

    const nextFocusIndex = Math.min(
      length - 1,
      startIndex + chars.length >= length
        ? length - 1
        : startIndex + chars.length,
    )
    focusBox(nextFocusIndex)
  }

  const boxSizeClasses =
    size === 'compact'
      ? 'h-11 min-w-0 flex-1 rounded-lg text-base sm:h-12 sm:rounded-xl sm:text-lg'
      : 'h-12 min-w-0 flex-1 rounded-xl text-lg sm:h-14 sm:text-xl'

  const containerGapClasses =
    size === 'compact' ? 'gap-1 sm:gap-1.5' : 'gap-2 sm:gap-2.5'

  return (
    <div
      ref={groupRef}
      role="group"
      aria-label={label}
      className={`flex w-full items-center ${containerGapClasses}`}
    >
      {Array.from({ length }, (_, index) => {
        const value = values[index] ?? ''
        const isFilled = value.length === 1
        const addGroupGap =
          typeof groupGapAfter === 'number' && index === groupGapAfter

        return (
          <input
            key={index}
            ref={(el) => {
              inputRefs.current[index] = el
            }}
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            autoComplete={index === 0 ? autoComplete : 'off'}
            aria-label={`${itemLabelPrefix} ${index + 1} of ${length}`}
            value={value}
            disabled={disabled}
            onChange={(event) => handleChange(index, event)}
            onKeyDown={(event) => handleKeyDown(index, event)}
            onPaste={(event) => handlePaste(index, event)}
            onFocus={(event) => event.currentTarget.select()}
            className={`${boxSizeClasses} ${
              addGroupGap ? 'ml-1 sm:ml-2' : ''
            } border text-center font-mono font-semibold tabular-nums caret-indigo-400 transition-all duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/75 disabled:cursor-not-allowed disabled:opacity-50 ${
              hasError
                ? 'border-rose-500/60 bg-rose-500/[0.06] text-rose-100 focus:border-rose-400'
                : isFilled
                  ? 'border-indigo-400/50 bg-indigo-500/[0.08] text-white shadow-[0_0_0_1px_rgba(129,140,248,0.18)] focus:border-indigo-400'
                  : 'border-white/10 bg-white/[0.03] text-white hover:border-white/20 focus:border-indigo-400 focus:bg-white/[0.05]'
            }`}
          />
        )
      })}
    </div>
  )
}
