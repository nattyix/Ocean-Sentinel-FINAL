import { speakForScenarioLevel } from '@/hooks/useVoiceAlerts'

interface ScenarioButtonsProps<T extends string> {
  levels: readonly T[]
  onSelect: (level: T) => void
}

const LEVEL_STYLE: Record<string, string> = {
  Calm: 'border-signal-500/40 text-signal-400 hover:bg-signal-500/10',
  Moderate: 'border-warning-500/40 text-warning-400 hover:bg-warning-500/10',
  Storm: 'border-critical-500/40 text-critical-400 hover:bg-critical-500/10',
}

/** Quick-fill scenario buttons — set every underlying field for a module
 * consistently, rather than leaving unedited fields at stale defaults. */
export function ScenarioButtons<T extends string>({ levels, onSelect }: ScenarioButtonsProps<T>) {
  return (
    <div className="mt-2 flex gap-2">
      {levels.map((level) => (
        <button
          key={level}
          type="button"
          onClick={() => {
            speakForScenarioLevel(level)
            onSelect(level)
          }}
          className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${LEVEL_STYLE[level] ?? ''}`}
        >
          {level}
        </button>
      ))}
    </div>
  )
}
