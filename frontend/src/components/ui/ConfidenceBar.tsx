interface ConfidenceBarProps {
  value: number // 0-1
  label?: string
}

/** Horizontal confidence/probability bar used across AI testing pages and the CV probability distribution. */
export function ConfidenceBar({ value, label }: ConfidenceBarProps) {
  const pct = Math.round(value * 100)
  return (
    <div className="flex flex-col gap-1">
      {label && (
        <div className="flex justify-between text-xs text-mist-400">
          <span>{label}</span>
          <span>{pct}%</span>
        </div>
      )}
      <div className="h-2 w-full overflow-hidden rounded-full bg-abyss-700">
        <div
          className="h-full rounded-full bg-signal-500 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
