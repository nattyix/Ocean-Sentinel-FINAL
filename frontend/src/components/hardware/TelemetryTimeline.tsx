interface TimelineSeries {
  label: string
  color: string
  values: number[]
}

interface TelemetryTimelineProps {
  series: TimelineSeries[]
  emptyLabel?: string
}

export function TelemetryTimeline({
  series,
  emptyLabel = 'No samples in this range.',
}: TelemetryTimelineProps) {
  const values = series.flatMap((item) => item.values).filter(Number.isFinite)
  if (values.length < 2) {
    return (
      <div className="flex h-56 items-center justify-center text-sm text-mist-500">
        {emptyLabel}
      </div>
    )
  }

  const width = 900
  const height = 230
  const inset = { top: 18, right: 16, bottom: 30, left: 48 }
  const min = Math.min(...values)
  const max = Math.max(...values)
  const padding = Math.max((max - min) * 0.12, 0.1)
  const yMin = min - padding
  const yMax = max + padding
  const plotWidth = width - inset.left - inset.right
  const plotHeight = height - inset.top - inset.bottom
  const y = (value: number) => inset.top + ((yMax - value) / (yMax - yMin)) * plotHeight
  const path = (data: number[]) =>
    data
      .map((value, index) => {
        const x = inset.left + (index / Math.max(data.length - 1, 1)) * plotWidth
        return `${index === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y(value).toFixed(1)}`
      })
      .join(' ')

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-4">
        {series.map((item) => (
          <span
            key={item.label}
            className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-mist-400"
          >
            <span className="h-1.5 w-4 rounded-full" style={{ backgroundColor: item.color }} />
            {item.label}
          </span>
        ))}
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-56 w-full"
        preserveAspectRatio="none"
        role="img"
      >
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const gridY = inset.top + ratio * plotHeight
          return (
            <g key={ratio}>
              <line
                x1={inset.left}
                y1={gridY}
                x2={width - inset.right}
                y2={gridY}
                stroke="#172c4d"
                strokeWidth="1"
              />
              <text
                x={inset.left - 8}
                y={gridY + 3}
                textAnchor="end"
                fill="#64748b"
                fontSize="9"
                fontFamily="monospace"
              >
                {(yMax - ratio * (yMax - yMin)).toFixed(1)}
              </text>
            </g>
          )
        })}
        {series.map((item) => (
          <path
            key={item.label}
            d={path(item.values)}
            fill="none"
            stroke={item.color}
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        <text x={inset.left} y={height - 7} fill="#64748b" fontSize="9">
          EARLIEST
        </text>
        <text x={width - inset.right} y={height - 7} textAnchor="end" fill="#5eead4" fontSize="9">
          LIVE
        </text>
      </svg>
    </div>
  )
}
