import type { ReactNode } from 'react'

export function SourceBadge({
  children,
  tone = 'real',
}: {
  children: ReactNode
  tone?: 'real' | 'derived' | 'simulated' | 'unavailable'
}) {
  const style =
    tone === 'real'
      ? 'border-signal-500/30 bg-signal-500/10 text-signal-400'
      : tone === 'derived'
        ? 'border-warning-500/30 bg-warning-500/10 text-warning-400'
        : tone === 'simulated'
          ? 'border-critical-500/40 bg-critical-500/10 text-critical-400'
          : 'border-abyss-600 bg-abyss-800 text-mist-500'
  return (
    <span
      className={`rounded border px-2 py-0.5 font-mono text-[9px] uppercase tracking-widest ${style}`}
    >
      {children}
    </span>
  )
}

export function Reading({
  label,
  value,
  unit,
}: {
  label: string
  value: string | number
  unit?: string
}) {
  return (
    <div className="rounded-lg border border-abyss-700/50 bg-abyss-900/40 p-3">
      <p className="text-[9px] uppercase tracking-widest text-mist-600">{label}</p>
      <p className="mt-1 font-mono text-lg font-semibold text-white">
        {value}
        {unit && <span className="ml-1 text-[10px] font-normal text-mist-500">{unit}</span>}
      </p>
    </div>
  )
}
