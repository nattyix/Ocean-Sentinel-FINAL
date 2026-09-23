import { cn } from '@/lib/cn'

interface PriorityBadgeProps {
  priority: 'info' | 'advisory' | 'urgent'
}

const STYLES: Record<PriorityBadgeProps['priority'], string> = {
  info: 'bg-mist-500/10 text-mist-400',
  advisory: 'bg-warning-500/10 text-warning-400',
  urgent: 'bg-critical-500/10 text-critical-400',
}

/** Priority pill for fusion recommendations. */
export function PriorityBadge({ priority }: PriorityBadgeProps) {
  return (
    <span
      className={cn(
        'rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide',
        STYLES[priority],
      )}
    >
      {priority}
    </span>
  )
}
