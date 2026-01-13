import { motion } from 'framer-motion'
import { Check, Circle, Loader2 } from 'lucide-react'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { cn } from '@/lib/utils'
import type { WorkflowStatus } from '@/api/types'

interface Phase {
  key: WorkflowStatus
  label: string
}

interface WorkflowProgressProps {
  currentStatus: WorkflowStatus
  className?: string
}

export function WorkflowProgress({ currentStatus, className }: WorkflowProgressProps) {
  const language = useLanguage()
  const t = getTranslation(language)

  const phases: Phase[] = [
    { key: 'initializing', label: t.status.initializing },
    { key: 'researching', label: t.status.researching },
    { key: 'analyzing', label: t.status.analyzing },
    { key: 'writing', label: t.status.writing },
    { key: 'editing', label: t.status.editing },
    { key: 'quality_check', label: t.status.quality_check },
    { key: 'generating_pdf', label: t.status.generating_pdf },
    { key: 'completed', label: t.status.completed },
  ]

  const currentIndex = phases.findIndex((p) => p.key === currentStatus)

  const getPhaseStatus = (index: number) => {
    if (currentStatus === 'failed' || currentStatus === 'cancelled') {
      if (index < currentIndex) return 'completed'
      if (index === currentIndex) return 'error'
      return 'pending'
    }
    if (index < currentIndex) return 'completed'
    if (index === currentIndex) return 'active'
    return 'pending'
  }

  return (
    <div className={cn('space-y-4', className)}>
      <div className="flex items-center justify-between">
        {phases.map((phase, index) => {
          const status = getPhaseStatus(index)

          return (
            <div key={phase.key} className="flex flex-col items-center">
              {/* Connector line */}
              {index > 0 && (
                <div className="absolute hidden md:block">
                  <motion.div
                    className={cn(
                      'h-0.5 w-full absolute -left-full top-1/2',
                      status === 'pending' ? 'bg-dark-700' : 'bg-primary-500'
                    )}
                    initial={{ scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
              )}

              {/* Phase indicator */}
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                transition={{ delay: index * 0.1 }}
                className={cn(
                  'relative flex h-10 w-10 items-center justify-center rounded-full border-2 transition-colors',
                  {
                    'border-primary-500 bg-primary-500/20': status === 'active',
                    'border-accent-green bg-accent-green/20': status === 'completed',
                    'border-accent-red bg-accent-red/20': status === 'error',
                    'border-dark-600 bg-dark-800': status === 'pending',
                  }
                )}
              >
                {status === 'completed' && (
                  <Check className="h-5 w-5 text-accent-green" />
                )}
                {status === 'active' && (
                  <Loader2 className="h-5 w-5 text-primary-400 animate-spin" />
                )}
                {status === 'error' && (
                  <span className="h-5 w-5 text-accent-red font-bold">!</span>
                )}
                {status === 'pending' && (
                  <Circle className="h-4 w-4 text-dark-600" />
                )}
              </motion.div>

              {/* Phase label */}
              <span
                className={cn(
                  'mt-2 text-xs text-center max-w-[80px] hidden md:block',
                  {
                    'text-primary-400 font-medium': status === 'active',
                    'text-accent-green': status === 'completed',
                    'text-accent-red': status === 'error',
                    'text-dark-500': status === 'pending',
                  }
                )}
              >
                {phase.label}
              </span>
            </div>
          )
        })}
      </div>

      {/* Mobile: Current phase label */}
      <div className="md:hidden text-center">
        <span className="text-sm text-dark-300">
          {currentIndex >= 0 ? phases[currentIndex]?.label : currentStatus}
        </span>
      </div>
    </div>
  )
}
