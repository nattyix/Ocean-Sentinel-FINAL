import { Card } from '@/components/ui/Card'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { PriorityBadge } from '@/components/ui/PriorityBadge'
import { MiniGauge } from '@/components/ui/MiniGauge'
import type { FusionResult } from '@/types/fusion'

interface CommandCenterPanelProps {
  result: FusionResult | null
  isLoading: boolean
}

/** Mission Control's primary status readout — overall risk, confidence,
 * module health, and the top recommendation, all from the real fusion result. */
export function CommandCenterPanel({ result, isLoading }: CommandCenterPanelProps) {
  return (
    <Card className="flex flex-col gap-4">
      <p className="text-sm font-medium text-white">Command Center</p>

      {isLoading && <p className="text-xs text-mist-500">Running fusion…</p>}

      {result && (
        <>
          <div className="flex items-center justify-between">
            <StatusBadge
              passed={result.overallRisk === 'SAFE' || result.overallRisk === 'LOW'}
              label={result.overallRisk}
            />
            <span className="text-xs text-mist-500">
              {new Date(result.predictionTimestamp).toLocaleTimeString()}
            </span>
          </div>

          <div className="flex justify-center">
            <MiniGauge value={result.overallConfidence} label="Confidence" />
          </div>

          <div>
            <p className="mb-1.5 text-xs uppercase tracking-wide text-mist-500">System Health</p>
            <div className="flex flex-col gap-1.5">
              {result.moduleDetails.map((m) => (
                <div key={m.module} className="flex items-center justify-between text-xs">
                  <span className="text-mist-400">{m.module}</span>
                  <StatusBadge passed={m.available} label={m.available ? 'online' : 'offline'} />
                </div>
              ))}
            </div>
          </div>

          {result.recommendations.length > 0 && result.recommendations[0] && (
            <div>
              <p className="mb-1.5 text-xs uppercase tracking-wide text-mist-500">
                Top Recommendation
              </p>
              <div className="flex items-start justify-between gap-2 rounded-md border border-abyss-600/50 p-2.5">
                <span className="text-xs text-white">{result.recommendations[0].action}</span>
                <PriorityBadge priority={result.recommendations[0].priority} />
              </div>
            </div>
          )}
        </>
      )}

      {!result && !isLoading && (
        <p className="text-xs text-mist-500">Trigger a scenario to see live fusion output.</p>
      )}
    </Card>
  )
}
