import { cn } from '@/lib/cn'

interface StatusBadgeProps {
  passed: boolean
  label: string
}

/** Small pass/fail pill used on the data quality dashboard. */
export function StatusBadge({ passed, label }: StatusBadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium',
        passed ? 'bg-signal-500/10 text-signal-400' : 'bg-critical-500/10 text-critical-400',
      )}
    >
      <span
        className={cn('h-1.5 w-1.5 rounded-full', passed ? 'bg-signal-400' : 'bg-critical-400')}
      />
      {label}
    </span>
  )
}
