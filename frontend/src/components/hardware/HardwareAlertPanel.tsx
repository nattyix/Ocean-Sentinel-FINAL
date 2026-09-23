import { Card } from '@/components/ui/Card'
import { cn } from '@/lib/cn'
import type { CommandOut, HardwareCommand } from '@/types/hardware'

interface HardwareAlertPanelProps {
  currentCommand: CommandOut | undefined
  history: CommandOut[] | undefined
  isLoading: boolean
}

const LEDS: Record<HardwareCommand, { color: string; glow: string; label: string }> = {
  SAFE: { color: 'bg-signal-400', glow: 'shadow-signal-400/60', label: 'green' },
  WARNING: { color: 'bg-warning-400', glow: 'shadow-warning-400/60', label: 'yellow' },
  CRITICAL: { color: 'bg-critical-500', glow: 'shadow-critical-500/60', label: 'red' },
}

function LedDot({ active, tone }: { active: boolean; tone: (typeof LEDS)[HardwareCommand] }) {
  return (
    <span
      className={cn(
        'h-4 w-4 rounded-full border border-abyss-600 transition-all',
        active ? cn(tone.color, 'shadow-[0_0_12px]', tone.glow) : 'bg-abyss-800',
      )}
    />
  )
}

export function HardwareAlertPanel({
  currentCommand,
  history,
  isLoading,
}: HardwareAlertPanelProps) {
  const command = currentCommand?.command ?? 'SAFE'
  const buzzerOn = command === 'CRITICAL'

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-white">Physical Alert State</p>
        {isLoading && (
          <span className="text-[10px] uppercase tracking-widest text-mist-600">syncing</span>
        )}
      </div>

      {/* LED / buzzer readout */}
      <div className="flex items-center justify-between rounded-lg border border-abyss-700/60 bg-abyss-900/40 px-4 py-3">
        <div className="flex items-center gap-3">
          {(['SAFE', 'WARNING', 'CRITICAL'] as HardwareCommand[]).map((tone) => (
            <LedDot key={tone} active={command === tone} tone={LEDS[tone]} />
          ))}
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="text-mist-400">
            Buzzer:{' '}
            <span className={cn('font-medium', buzzerOn ? 'text-critical-400' : 'text-mist-300')}>
              {buzzerOn ? 'ON' : 'OFF'}
            </span>
          </span>
          <span
            className={cn(
              'rounded-full px-2.5 py-1 text-xs font-semibold',
              command === 'CRITICAL'
                ? 'bg-critical-500/15 text-critical-400'
                : command === 'WARNING'
                  ? 'bg-warning-500/15 text-warning-400'
                  : 'bg-signal-500/15 text-signal-400',
            )}
          >
            {command}
          </span>
        </div>
      </div>

      {currentCommand ? (
        <div className="flex flex-col gap-1.5 text-xs">
          <p className="text-mist-400">{currentCommand.message}</p>
          <p className="text-mist-600">
            {currentCommand.source} · issued{' '}
            {new Date(currentCommand.issuedAt).toLocaleTimeString()}
            {currentCommand.ackedAt ? ' · acked' : ' · awaiting ack'}
          </p>
          {currentCommand.nav_advisory?.hazard_detected && (
            <p className="rounded-md border border-warning-500/25 bg-warning-500/5 px-2 py-1.5 text-warning-300">
              Nav advisory: {currentCommand.nav_advisory.message}
            </p>
          )}
        </div>
      ) : (
        <p className="text-xs text-mist-600">
          No command issued yet. Run a fusion prediction or the demo below.
        </p>
      )}

      {/* Command history */}
      <div className="flex flex-col gap-1.5">
        <p className="text-[10px] uppercase tracking-widest text-mist-600">Command History</p>
        {history && history.length > 0 ? (
          <div className="flex max-h-44 flex-col gap-1 overflow-y-auto">
            {history.map((entry) => (
              <div
                key={entry.commandId}
                className="flex items-center justify-between border-b border-abyss-700/40 py-1.5 text-xs"
              >
                <span className="flex items-center gap-2">
                  <span className={cn('h-1.5 w-1.5 rounded-full', LEDS[entry.command].color)} />
                  <span className="font-mono text-mist-300">#{entry.commandId}</span>
                  <span className="text-mist-400">{entry.command}</span>
                </span>
                <span className="text-mist-600">
                  {new Date(entry.issuedAt).toLocaleTimeString()} · {entry.source}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-mist-600">None</p>
        )}
      </div>

      <p className="text-[10px] leading-relaxed text-mist-600">
        Alert commands are generated server-side from real Fusion Engine results and applied by the
        ESP32. SAFE = green LED, MODERATE = yellow, HIGH/CRITICAL = red + buzzer.
      </p>
    </Card>
  )
}
