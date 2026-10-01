import { useRef, useState } from 'react'
import { speakForRisk } from '@/hooks/useVoiceAlerts'
import { useMutation } from '@tanstack/react-query'
import { DarkMap } from '@/components/missionControl/DarkMap'
import { CommandCenterPanel } from '@/components/missionControl/CommandCenterPanel'
import { TimelineScrubber } from '@/components/missionControl/TimelineScrubber'
import { SimulationPanel } from '@/components/missionControl/SimulationPanel'
import { LayerTogglePanel } from '@/components/missionControl/LayerTogglePanel'
import { VesselInfoPanel } from '@/components/missionControl/VesselInfoPanel'
import { ActivityFeed } from '@/components/missionControl/ActivityFeed'
import { buildActivityEntries, type ActivityEntry } from '@/lib/activityFeed'
import { apiClient } from '@/lib/apiClient'
import {
  WAVE_SCENARIOS,
  GEOMAGNETIC_SCENARIOS,
  COMMUNICATION_SCENARIOS,
} from '@/lib/fusionScenarios'
import type { ScenarioLevel } from '@/lib/fusionScenarios'
import type { FusionPredictRequest, FusionResult } from '@/types/fusion'
import type { LayerToggleState } from '@/types/missionControl'

const DEFAULT_LAYERS: LayerToggleState = {
  wave: true,
  geomagnetic: true,
  communication: true,
  aiRisk: true,
}

/**
 * Mission Control — Sprint 5's Maritime Command Center. A 2D map (Leaflet,
 * not a 3D globe — see docs/mission-control.md for why) visualizing the real
 * Sprint 4 Fusion Intelligence output: live risk zone, simulated vessels and
 * real buoy stations, a timeline scrubber over the fusion engine's real
 * 5-horizon projection, one-click scenario simulation, and an honest AI
 * activity feed (real module results, staggered for presentation — see
 * ActivityFeed.tsx for why it's not a fabricated sequential animation).
 */
export function MissionControlPage() {
  const [layers, setLayers] = useState<LayerToggleState>(DEFAULT_LAYERS)
  const [selectedVesselId, setSelectedVesselId] = useState<string | null>(null)
  const [activeTimelineIndex, setActiveTimelineIndex] = useState(0)
  const [activityEntries, setActivityEntries] = useState<ActivityEntry[]>([])
  const manualSimulationVoiceRef = useRef(false)

  const mutation = useMutation({
    mutationFn: (payload: FusionPredictRequest) =>
      apiClient.post<FusionResult>('/api/v1/fusion/predict', payload),
    onSuccess: (data) => {
      setActiveTimelineIndex(0)
      setActivityEntries((prev) =>
        [...buildActivityEntries(data, new Date()), ...prev].slice(0, 30),
      )
      if (manualSimulationVoiceRef.current) {
        manualSimulationVoiceRef.current = false
      } else {
        speakForRisk(data.overallRisk)
      }
    },
  })

  function triggerScenario(level: ScenarioLevel): void {
    manualSimulationVoiceRef.current = true
    mutation.mutate({
      wave: WAVE_SCENARIOS[level],
      geomagnetic: GEOMAGNETIC_SCENARIOS[level],
      communication: COMMUNICATION_SCENARIOS[level],
      cv_image_base64: null,
    })
  }

  const result = mutation.data ?? null
  const activePoint = result?.riskTimeline[activeTimelineIndex] ?? null
  const displayedRiskTier = activePoint?.risk_tier ?? 'SAFE'
  const displayedRiskScore = activePoint?.risk_score ?? 0

  return (
    <div className="flex h-full flex-col gap-4">
      <div>
        <h1 className="text-lg font-semibold text-white">Mission Control</h1>
        <p className="text-sm text-mist-500">
          Live maritime command center — real Fusion Intelligence output visualized on a map
        </p>
      </div>

      <div className="grid flex-1 grid-cols-1 gap-4 xl:grid-cols-[280px_1fr_300px]">
        <div className="flex flex-col gap-4">
          <SimulationPanel onTrigger={triggerScenario} isPending={mutation.isPending} />
          <LayerTogglePanel layers={layers} onChange={setLayers} />
        </div>

        <div className="min-h-[520px] overflow-hidden rounded-xl border border-abyss-600/40">
          <DarkMap
            layers={layers}
            riskTier={displayedRiskTier}
            riskScore={displayedRiskScore}
            overallRiskTier={result?.overallRisk ?? 'SAFE'}
            selectedVesselId={selectedVesselId}
            onSelectVessel={setSelectedVesselId}
          />
        </div>

        <div className="flex flex-col gap-4">
          <CommandCenterPanel result={result} isLoading={mutation.isPending} />
          {selectedVesselId && (
            <VesselInfoPanel
              vesselId={selectedVesselId}
              onClose={() => setSelectedVesselId(null)}
            />
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <TimelineScrubber
          timeline={result?.riskTimeline ?? []}
          activeIndex={activeTimelineIndex}
          onSelect={setActiveTimelineIndex}
        />
        <ActivityFeed entries={activityEntries} />
      </div>
    </div>
  )
}
