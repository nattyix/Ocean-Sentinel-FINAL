/**
 * Builds real activity entries from a genuine FusionResult — one entry per
 * module's actual reported status, plus the overall verdict, staggered with
 * a reveal delay for dramatic effect (a presentation choice, not a claim
 * about how the computation actually happened). See ActivityFeed.tsx.
 */

import type { FusionResult } from '@/types/fusion'

export interface ActivityEntry {
  id: string
  timestamp: string
  message: string
}

export function buildActivityEntries(result: FusionResult, triggeredAt: Date): ActivityEntry[] {
  const time = (offsetMs: number) =>
    new Date(triggeredAt.getTime() + offsetMs).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })

  const entries: ActivityEntry[] = [
    { id: `${triggeredAt.getTime()}-trigger`, timestamp: time(0), message: 'Simulation triggered' },
  ]

  result.moduleDetails.forEach((m, i) => {
    entries.push({
      id: `${triggeredAt.getTime()}-${m.module}`,
      timestamp: time(150 * (i + 1)),
      message: m.available
        ? `${m.module}: ${m.raw_summary}`
        : `${m.module}: unavailable (${m.unavailable_reason})`,
    })
  })

  entries.push({
    id: `${triggeredAt.getTime()}-fusion`,
    timestamp: time(150 * (result.moduleDetails.length + 1)),
    message: `Fusion complete: ${result.overallRisk} (${Math.round(result.overallConfidence * 100)}% confidence)`,
  })

  if (result.recommendations[0]) {
    entries.push({
      id: `${triggeredAt.getTime()}-rec`,
      timestamp: time(150 * (result.moduleDetails.length + 2)),
      message: `Recommendation: ${result.recommendations[0].action}`,
    })
  }

  return entries
}
