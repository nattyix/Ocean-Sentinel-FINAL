import { AnimatePresence, motion } from 'framer-motion'
import { cn } from '@/lib/cn'
import type { RiskTier } from '@/config/theme'
import { riskTierLabel } from '@/config/theme'

interface AlertProps {
  tier: RiskTier
  title: string
  description?: string
  timestamp?: string
  onDismiss?: () => void
}

const tierStyles: Record<RiskTier, string> = {
  nominal: 'border-signal-500/40 bg-signal-500/5 text-signal-400',
  warning: 'border-warning-500/40 bg-warning-500/5 text-warning-400',
  critical: 'border-critical-500/40 bg-critical-500/5 text-critical-400',
}

/** Alert/notification banner used in the Sentinel Log and status bar. */
export function Alert({ tier, title, description, timestamp, onDismiss }: AlertProps) {
  return (
    <AnimatePresence>
      <motion.div
        role="alert"
        initial={{ opacity: 0, x: -8 }}
        animate={{ opacity: 1, x: 0 }}
        exit={{ opacity: 0, x: 8 }}
        transition={{ duration: 0.2 }}
        className={cn(
          'flex items-start justify-between rounded-lg border px-4 py-3',
          tierStyles[tier],
        )}
      >
        <div>
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-semibold uppercase tracking-widest">
              {riskTierLabel[tier]}
            </span>
            {timestamp && <span className="text-[10px] text-mist-500">{timestamp}</span>}
          </div>
          <p className="mt-1 text-sm font-medium text-white">{title}</p>
          {description && <p className="mt-0.5 text-xs text-mist-400">{description}</p>}
        </div>
        {onDismiss && (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss alert"
            className="ml-3 text-mist-500 transition-colors hover:text-white"
          >
            ×
          </button>
        )}
      </motion.div>
    </AnimatePresence>
  )
}
