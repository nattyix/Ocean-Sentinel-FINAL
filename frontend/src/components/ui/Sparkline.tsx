interface SparklineProps {
  values: number[]
  color?: string
  height?: number
}

/** Minimal inline SVG line chart for loss/accuracy curves — no charting library dependency for one shape. */
export function Sparkline({
  values,
  color = 'var(--color-signal-400)',
  height = 48,
}: SparklineProps) {
  if (values.length === 0) {
    return <p className="text-xs text-mist-500">No data</p>
  }

  const width = 240
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1

  const points = values
    .map((v, i) => {
      const x = (i / Math.max(values.length - 1, 1)) * width
      const y = height - ((v - min) / range) * height
      return `${x},${y}`
    })
    .join(' ')

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" style={{ height }}>
      <polyline points={points} fill="none" stroke={color} strokeWidth={2} />
    </svg>
  )
}
