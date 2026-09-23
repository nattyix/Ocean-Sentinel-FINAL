import { Card } from '@/components/ui/Card'
import { StatusBadge } from '@/components/ui/StatusBadge'
import type { RiskTimelinePoint } from '@/types/fusion'

interface TimelineScrubberProps {
  timeline: RiskTimelinePoint[]
  activeIndex: number
  onSelect: (index: number) => void
}

/** Drives the map's risk overlay through the fusion engine's real 5-horizon
 * projection — a documented heuristic (see docs/fusion-engine.md), not a
 * trained forecast, surfaced honestly rather than dressed up as a prediction. */
export function TimelineScrubber({ timeline, activeIndex, onSelect }: TimelineScrubberProps) {
  if (timeline.length === 0) {
    return (
      <Card>
        <p className="text-xs text-mist-500">Run a prediction to see the risk timeline.</p>
      </Card>
    )
  }

  return (
    <Card>
      <p className="mb-3 text-sm font-medium text-white">Risk Timeline</p>
      <div className="grid grid-cols-5 gap-2">
        {timeline.map((point, i) => (
          <button
            key={point.horizon}
            type="button"
            onClick={() => onSelect(i)}
            className={`flex flex-col items-center gap-1 rounded-lg border p-2.5 transition-colors ${
              i === activeIndex
                ? 'border-signal-500/60 bg-signal-500/10'
                : 'border-abyss-600/50 hover:border-abyss-500'
            }`}
          >
            <span className="text-[10px] uppercase tracking-wide text-mist-500">
              {point.horizon}
            </span>
            <span className="text-base font-semibold text-white">
              {Math.round(point.risk_score * 100)}
            </span>
            <StatusBadge
              passed={point.risk_tier === 'SAFE' || point.risk_tier === 'LOW'}
              label={point.risk_tier}
            />
          </button>
        ))}
      </div>
      <p className="mt-2 text-[11px] text-mist-600">
        Heuristic projection (persistence + decay toward baseline) — not a trained forecast.
      </p>
    </Card>
  )
}
