import { Card } from '@/components/ui/Card'
import type { LayerToggleState } from '@/types/missionControl'

interface LayerTogglePanelProps {
  layers: LayerToggleState
  onChange: (layers: LayerToggleState) => void
}

const LABELS: Record<keyof LayerToggleState, string> = {
  wave: 'Wave Stations',
  geomagnetic: 'Geomagnetic',
  communication: 'Communication',
  aiRisk: 'AI Risk Zone',
}

export function LayerTogglePanel({ layers, onChange }: LayerTogglePanelProps) {
  return (
    <Card>
      <p className="mb-3 text-sm font-medium text-white">Layers</p>
      <div className="flex flex-col gap-2">
        {(Object.keys(LABELS) as (keyof LayerToggleState)[]).map((key) => (
          <label key={key} className="flex items-center gap-2 text-xs text-mist-400">
            <input
              type="checkbox"
              checked={layers[key]}
              onChange={(e) => onChange({ ...layers, [key]: e.target.checked })}
            />
            {LABELS[key]}
          </label>
        ))}
      </div>
    </Card>
  )
}
