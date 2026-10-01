import { useState } from 'react'
import { Card } from '@/components/ui/Card'
import { speakForScenarioLevel } from '@/hooks/useVoiceAlerts'
import { SCENARIO_LEVELS, type ScenarioLevel } from '@/lib/fusionScenarios'

interface SimulationPanelProps {
  onTrigger: (level: ScenarioLevel) => void
  isPending: boolean
}

const LEVEL_DESCRIPTION: Record<ScenarioLevel, string> = {
  Calm: 'Normal operations across all modules',
  Moderate: 'Elevated wave, geomagnetic, and communication conditions',
  Storm: 'Rogue-wave-favorable seas, geomagnetic storm, communication near-failure',
}

/** Simulation Mode — triggers a coherent scenario across all three fusion
 * input modules at once and re-runs live fusion, driving the whole map
 * (risk zone color/pulse, command center, timeline) from one real prediction. */
export function SimulationPanel({ onTrigger, isPending }: SimulationPanelProps) {
  const [lastTriggered, setLastTriggered] = useState<ScenarioLevel | null>(null)

  return (
    <Card>
      <p className="mb-3 text-sm font-medium text-white">Simulation Mode</p>
      <div className="flex flex-col gap-2">
        {SCENARIO_LEVELS.map((level) => (
          <button
            key={level}
            type="button"
            disabled={isPending}
            onClick={() => {
              speakForScenarioLevel(level)
              setLastTriggered(level)
              onTrigger(level)
            }}
            className={`flex flex-col items-start gap-0.5 rounded-md border p-2.5 text-left transition-colors disabled:opacity-50 ${
              lastTriggered === level
                ? 'border-signal-500/60 bg-signal-500/10'
                : 'border-abyss-600/50 hover:border-abyss-500'
            }`}
          >
            <span className="text-xs font-medium text-white">{level}</span>
            <span className="text-[11px] text-mist-500">{LEVEL_DESCRIPTION[level]}</span>
          </button>
        ))}
      </div>
      {isPending && <p className="mt-2 text-xs text-signal-400">Running fusion…</p>}
    </Card>
  )
}
