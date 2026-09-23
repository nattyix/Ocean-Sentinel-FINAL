import type { MaritimeRisk } from '@/types/fusion'

interface RiskGaugeProps {
  riskScore: number // 0-1
  riskTier: MaritimeRisk
}

const TIER_COLOR: Record<MaritimeRisk, string> = {
  SAFE: 'var(--color-signal-400)',
  LOW: 'var(--color-signal-500)',
  MODERATE: 'var(--color-warning-400)',
  HIGH: 'var(--color-warning-600)',
  CRITICAL: 'var(--color-critical-500)',
}

/** Radial arc gauge for the overall maritime risk score — the dashboard's centerpiece. */
export function RiskGauge({ riskScore, riskTier }: RiskGaugeProps) {
  const size = 220
  const strokeWidth = 16
  const radius = (size - strokeWidth) / 2
  const center = size / 2

  // 270-degree arc, starting at 135deg (bottom-left) going clockwise to 45deg (bottom-right)
  const startAngle = 135
  const sweepAngle = 270
  const arcLength = (2 * Math.PI * radius * sweepAngle) / 360
  const filledLength = arcLength * riskScore

  const toRad = (deg: number) => (deg * Math.PI) / 180
  const arcPoint = (angleDeg: number) => {
    const rad = toRad(angleDeg)
    return {
      x: center + radius * Math.cos(rad),
      y: center + radius * Math.sin(rad),
    }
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
          stroke={TIER_COLOR[riskTier]}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={`${filledLength} ${arcLength}`}
          style={{ transition: 'stroke-dasharray 0.6s ease-out' }}
        />
        <text
          x={center}
          y={center - 6}
          textAnchor="middle"
          className="fill-white"
          style={{ fontSize: 36, fontWeight: 700 }}
        >
          {Math.round(riskScore * 100)}
        </text>
        <text
          x={center}
          y={center + 24}
          textAnchor="middle"
          fill={TIER_COLOR[riskTier]}
          style={{ fontSize: 15, fontWeight: 600, letterSpacing: '0.08em' }}
        >
          {riskTier}
        </text>
      </svg>
    </div>
  )
}
