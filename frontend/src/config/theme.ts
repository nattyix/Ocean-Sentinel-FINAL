/**
 * Central theme configuration for "The Watch" UI.
 * Colors here mirror the CSS custom properties defined in index.css
 * (@theme block) so TypeScript code — e.g. chart libraries, inline
 * style calculations — can reference the same palette without
 * duplicating hex values.
 */

export type RiskTier = 'nominal' | 'warning' | 'critical'

export const riskTierColor: Record<RiskTier, string> = {
  nominal: 'var(--color-signal-500)',
  warning: 'var(--color-warning-500)',
  critical: 'var(--color-critical-500)',
}

export const riskTierLabel: Record<RiskTier, string> = {
  nominal: 'Nominal',
  warning: 'Warning',
  critical: 'Critical',
}

/** Maps a fused risk index (0-1) to a discrete display tier. */
export function riskIndexToTier(riskIndex: number): RiskTier {
  if (riskIndex >= 0.7) return 'critical'
  if (riskIndex >= 0.4) return 'warning'
  return 'nominal'
}

export const theme = {
  colors: {
    abyss: {
      950: '#030a13',
      900: '#050b14',
      800: '#0a1524',
      700: '#10203a',
      600: '#172c4d',
      500: '#22385f',
    },
    signal: { 400: '#5eead4', 500: '#1fe1c4', 600: '#14b8a6' },
    warning: { 400: '#fbbf24', 500: '#f59e0b', 600: '#d97706' },
    critical: { 400: '#f87171', 500: '#ef4444', 600: '#dc2626' },
    mist: { 400: '#94a3b8', 500: '#64748b', 600: '#475569' },
  },
  motion: {
    fast: 0.15,
    base: 0.25,
    slow: 0.4,
  },
} as const
