import { Check, ChevronDown } from 'lucide-react'
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import type { CountryOption } from '../../types/country'

interface CountrySelectorProps {
  countries: CountryOption[]
  selected: CountryOption
  onSelect: (country: CountryOption) => void
  disabled?: boolean
}

export function CountrySelector({
  countries,
  selected,
  onSelect,
  disabled = false,
}: CountrySelectorProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [highlightedIndex, setHighlightedIndex] = useState(() =>
    Math.max(
      0,
      countries.findIndex((country) => country.code === selected.code),
    ),
  )

  const containerRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const listboxId = useId()
  const labelId = useId()

  useEffect(() => {
    if (!isOpen) return

    const handlePointerDown = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false)
      }
    }

    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [isOpen])

  const openMenu = () => {
    if (disabled) return
    const currentIndex = countries.findIndex(
      (country) => country.code === selected.code,
    )
    setHighlightedIndex(currentIndex >= 0 ? currentIndex : 0)
    setIsOpen(true)
  }

  const handleSelect = (country: CountryOption) => {
    onSelect(country)
    setIsOpen(false)
    triggerRef.current?.focus()
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return

    if (!isOpen) {
      if (
        event.key === 'ArrowDown' ||
        event.key === 'ArrowUp' ||
        event.key === 'Enter' ||
        event.key === ' '
      ) {
        event.preventDefault()
        openMenu()
      }
      return
    }

    switch (event.key) {
      case 'ArrowDown': {
        event.preventDefault()
        setHighlightedIndex((prev) => (prev + 1) % countries.length)
        break
      }
      case 'ArrowUp': {
        event.preventDefault()
        setHighlightedIndex((prev) =>
          prev - 1 < 0 ? countries.length - 1 : prev - 1,
        )
        break
      }
      case 'Home': {
        event.preventDefault()
        setHighlightedIndex(0)
        break
      }
      case 'End': {
        event.preventDefault()
        setHighlightedIndex(countries.length - 1)
        break
      }
      case 'Enter':
      case ' ': {
        event.preventDefault()
        const target = countries[highlightedIndex]
        if (target) {
          handleSelect(target)
        }
        break
      }
      case 'Escape':
      case 'Tab': {
        setIsOpen(false)
        break
      }
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <span id={labelId} className="sr-only">
        Country code
      </span>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-labelledby={labelId}
        aria-controls={isOpen ? listboxId : undefined}
        onClick={() => (isOpen ? setIsOpen(false) : openMenu())}
        onKeyDown={handleKeyDown}
        className="flex h-11 w-full items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-3 text-sm text-slate-100 transition-colors hover:border-white/20 hover:bg-white/[0.05] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/80 disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span className="flex items-center gap-2 truncate">
          <span className="text-base leading-none" aria-hidden="true">
            {selected.flag}
          </span>
          <span className="font-medium text-slate-100">{selected.name}</span>
          <span className="font-mono text-xs text-slate-400">
            {selected.dialCode}
          </span>
        </span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 text-slate-400 transition-transform duration-150 ${
            isOpen ? 'rotate-180' : ''
          }`}
          aria-hidden="true"
        />
      </button>

      {isOpen && (
        <ul
          id={listboxId}
          role="listbox"
          aria-labelledby={labelId}
          className="absolute left-0 right-0 z-30 mt-1.5 max-h-60 overflow-y-auto rounded-xl border border-white/12 bg-[#111625] p-1 shadow-[0_20px_40px_-12px_rgba(0,0,0,0.75)] backdrop-blur-xl"
        >
          {countries.map((country, index) => {
            const isSelected = country.code === selected.code
            const isHighlighted = index === highlightedIndex

            return (
              <li
                key={country.code}
                role="option"
                aria-selected={isSelected}
                onMouseEnter={() => setHighlightedIndex(index)}
                onMouseDown={(event) => {
                  event.preventDefault()
                  handleSelect(country)
                }}
                className={`flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-sm transition-colors ${
                  isHighlighted
                    ? 'bg-indigo-500/15 text-white'
                    : 'text-slate-300 hover:bg-white/[0.04]'
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <span className="text-base leading-none" aria-hidden="true">
                    {country.flag}
                  </span>
                  <span className="truncate font-medium">{country.name}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="font-mono text-xs text-slate-400">
                    {country.dialCode}
                  </span>
                  {isSelected && (
                    <Check
                      className="h-3.5 w-3.5 text-indigo-400"
                      aria-hidden="true"
                    />
                  )}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
