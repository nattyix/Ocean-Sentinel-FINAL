import type { ReactNode } from 'react'
import { Card } from '@/components/ui/Card'
import { cn } from '@/lib/cn'
import type { RiskTier } from '@/config/theme'
import { riskTierLabel } from '@/config/theme'

interface MetricCardProps {
  label: string
  value: string | number
  unit?: string
  tier?: RiskTier
  icon?: ReactNode
  trend?: 'up' | 'down' | 'flat'
}

const tierAccentClass: Record<RiskTier, string> = {
  nominal: 'text-signal-400 border-l-signal-500',
  warning: 'text-warning-400 border-l-warning-500',
  critical: 'text-critical-400 border-l-critical-500',
}

const trendGlyph: Record<NonNullable<MetricCardProps['trend']>, string> = {
  up: '▲',
  down: '▼',
  flat: '▬',
}

/** Single-metric readout used across the dashboard shell and station detail views. */
export function MetricCard({ label, value, unit, tier = 'nominal', icon, trend }: MetricCardProps) {
  return (
    <Card className={cn('border-l-2', tierAccentClass[tier])}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-mist-400">{label}</p>
          <p className="mt-2 flex items-baseline gap-1">
            <span className="text-2xl font-semibold text-white">{value}</span>
            {unit && <span className="text-sm text-mist-500">{unit}</span>}
          </p>
        </div>
        {icon && <div className="text-mist-500">{icon}</div>}
      </div>
      <div className="mt-3 flex items-center gap-2 text-xs text-mist-500">
        {trend && <span aria-hidden="true">{trendGlyph[trend]}</span>}
        <span>{riskTierLabel[tier]}</span>
      </div>
    </Card>
  )
}
