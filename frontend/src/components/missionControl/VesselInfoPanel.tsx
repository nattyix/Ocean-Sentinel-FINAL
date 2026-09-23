import { Card } from '@/components/ui/Card'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { SIMULATED_VESSELS } from '@/lib/oceanScene'

interface VesselInfoPanelProps {
  vesselId: string | null
  onClose: () => void
}

/** Click-through vessel detail panel — shows speed, destination, comm health,
 * per the Sprint 5 ship-visualization requirement. */
export function VesselInfoPanel({ vesselId, onClose }: VesselInfoPanelProps) {
  const vessel = SIMULATED_VESSELS.find((v) => v.id === vesselId)
  if (!vessel) return null

  return (
    <Card>
      <div className="mb-2 flex items-center justify-between">
        <p className="text-sm font-medium text-white">{vessel.name}</p>
        <button type="button" onClick={onClose} className="text-mist-500 hover:text-white">
          ×
        </button>
      </div>
      <div className="flex flex-col gap-1.5 text-xs text-mist-400">
        <div className="flex justify-between">
          <span>Destination</span>
          <span className="text-white">{vessel.destination}</span>
        </div>
        <div className="flex justify-between">
          <span>Speed</span>
          <span className="text-white">{vessel.speedKnots} kn</span>
        </div>
        <div className="flex justify-between">
          <span>Communication Health</span>
          <StatusBadge
            passed={vessel.commHealth >= 0.7}
            label={`${Math.round(vessel.commHealth * 100)}%`}
          />
        </div>
      </div>
      <p className="mt-3 text-[11px] text-mist-600">
        Simulated vessel — position and route are client-side simulation, not a real AIS feed.
      </p>
    </Card>
  )
}
