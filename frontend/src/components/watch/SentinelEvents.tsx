export interface WatchEvent {
  id: string
  timestamp: string
  severity: 'info' | 'success' | 'warning' | 'critical'
  title: string
  detail?: string
}

const SEVERITY_STYLE: Record<WatchEvent['severity'], { dot: string; text: string }> = {
  info: { dot: 'bg-mist-500', text: 'text-mist-400' },
  success: { dot: 'bg-signal-500', text: 'text-signal-400' },
  warning: { dot: 'bg-warning-500', text: 'text-warning-400' },
  critical: { dot: 'bg-critical-500', text: 'text-critical-400' },
}

/**
 * Live event log for The Watch. Entries are derived ONLY from real state
 * transitions observed in live telemetry (communication health changes, risk
 * level changes, sensor connect/disconnect, TEST MODE drills) — no history is
 * fabricated. Newest first.
 */
export function SentinelEvents({ events }: { events: WatchEvent[] }) {
  return (
    <div className="flex max-h-[280px] flex-col gap-0.5 overflow-y-auto pr-1">
      {events.length === 0 ? (
        <p className="py-6 text-center text-xs text-mist-600">
          Monitoring — events appear as system state changes.
        </p>
      ) : (
        events.map((e) => {
          const style = SEVERITY_STYLE[e.severity]
          return (
            <div
              key={e.id}
              className="flex items-start gap-2.5 rounded-md px-2 py-1.5 transition-colors hover:bg-abyss-800/40"
            >
              <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${style.dot}`} />
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <span className={`text-[11px] font-semibold tracking-wide ${style.text}`}>
                    {e.title}
                  </span>
                  <span className="shrink-0 font-mono text-[9px] text-mist-600">
                    {new Date(e.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                {e.detail && (
                  <p className="truncate text-[10px] leading-relaxed text-mist-500">{e.detail}</p>
                )}
              </div>
            </div>
          )
        })
      )}
    </div>
  )
}
