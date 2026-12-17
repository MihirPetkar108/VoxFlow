import { Check } from 'lucide-react'
import { Fragment } from 'react'
import type { OnboardingStep } from '../../types/auth'

interface StepDefinition {
  id: OnboardingStep
  label: string
}

const STEPS: StepDefinition[] = [
  { id: 'phone', label: 'Phone Number' },
  { id: 'otp', label: 'Verification' },
  { id: 'complete', label: 'Complete' },
]

interface StepIndicatorProps {
  currentStep: OnboardingStep
}

export function StepIndicator({ currentStep }: StepIndicatorProps) {
  const activeIndex = STEPS.findIndex((step) => step.id === currentStep)

  return (
    <nav aria-label="Verification progress" className="w-full">
      <ol className="flex items-center justify-between gap-2">
        {STEPS.map((step, index) => {
          const isComplete =
            index < activeIndex ||
            (currentStep === 'complete' && index === activeIndex)
          const isCurrent = index === activeIndex && currentStep !== 'complete'

          return (
            <Fragment key={step.id}>
              <li
                className="flex min-w-0 items-center gap-2"
                aria-current={isCurrent ? 'step' : undefined}
              >
                <span
                  className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold transition-all duration-300 ${
                    isComplete
                      ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/40'
                      : isCurrent
                        ? 'bg-indigo-500 text-white shadow-[0_0_16px_rgba(99,102,241,0.55)] ring-1 ring-indigo-300/50'
                        : 'bg-white/[0.04] text-slate-500 ring-1 ring-white/10'
                  }`}
                >
                  {isComplete ? (
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    index + 1
                  )}
                </span>
                <span
                  className={`truncate text-xs font-medium transition-colors duration-200 ${
                    isComplete
                      ? 'text-emerald-300/90'
                      : isCurrent
                        ? 'text-slate-100'
                        : 'text-slate-500'
                  }`}
                >
                  {step.label}
                </span>
              </li>

              {index < STEPS.length - 1 && (
                <div
                  aria-hidden="true"
                  className="h-px flex-1 bg-white/10 transition-colors duration-300"
                >
                  <div
                    className={`h-full transition-all duration-500 ${
                      index < activeIndex
                        ? 'w-full bg-gradient-to-r from-emerald-400/70 to-indigo-400/70'
                        : 'w-0 bg-indigo-400'
                    }`}
                  />
                </div>
              )}
            </Fragment>
          )
        })}
      </ol>
    </nav>
  )
}
