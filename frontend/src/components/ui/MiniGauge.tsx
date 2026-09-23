interface MiniGaugeProps {
  value: number // 0-1
  label: string
  color?: string
  size?: number
}

/** Smaller arc gauge for secondary metrics (confidence, health scores) —
 * shares the same 270° arc geometry as RiskGauge but without risk-tier
 * semantics, so it can represent any 0-1 value with a custom label/color. */
export function MiniGauge({
  value,
  label,
  color = 'var(--color-signal-400)',
  size = 120,
}: MiniGaugeProps) {
  const strokeWidth = 10
  const radius = (size - strokeWidth) / 2
  const center = size / 2

  const startAngle = 135
  const sweepAngle = 270
  const arcLength = (2 * Math.PI * radius * sweepAngle) / 360
  const filledLength = arcLength * Math.max(0, Math.min(1, value))

  const toRad = (deg: number) => (deg * Math.PI) / 180
  const arcPoint = (angleDeg: number) => {
    const rad = toRad(angleDeg)
    return { x: center + radius * Math.cos(rad), y: center + radius * Math.sin(rad) }
  }

  const start = arcPoint(startAngle)
  const end = arcPoint(startAngle + sweepAngle)
  const largeArc = sweepAngle > 180 ? 1 : 0
  const trackPath = `M ${start.x} ${start.y} A ${radius} ${radius} 0 ${largeArc} 1 ${end.x} ${end.y}`

  return (
    <div className="flex flex-col items-center">
      <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size}>
        <path
          d={trackPath}
          fill="none"
          stroke="var(--color-abyss-600)"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
        />
        <path
          d={trackPath}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={`${filledLength} ${arcLength}`}
          style={{ transition: 'stroke-dasharray 0.6s ease-out' }}
        />
        <text
          x={center}
          y={center + 6}
          textAnchor="middle"
          className="fill-white"
          style={{ fontSize: 20, fontWeight: 700 }}
        >
          {Math.round(value * 100)}%
        </text>
      </svg>
      <span className="mt-1 text-[10px] uppercase tracking-wide text-mist-500">{label}</span>
    </div>
  )
}
