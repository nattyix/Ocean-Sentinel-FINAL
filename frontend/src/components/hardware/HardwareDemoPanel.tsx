import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { Loading } from '@/components/ui/Loading'
import { speak } from '@/hooks/useVoiceAlerts'
import { apiClient } from '@/lib/apiClient'
import {
  COMMUNICATION_SCENARIOS,
  GEOMAGNETIC_SCENARIOS,
  WAVE_SCENARIOS,
} from '@/lib/fusionScenarios'
import type { FusionPredictRequest, FusionResult } from '@/types/fusion'
import {
  HARDWARE_DEVICE_ID,
  type CommandOut,
  type NavigationAdvisoryPayload,
  type NavigationAdvisoryRequest,
  type NavigationAdvisoryResult,
} from '@/types/hardware'

const DEMO_HAZARD = { lat: 36.785, lon: -122.398, radiusKm: 15 }
const DEMO_VESSEL = { lat: 36.4, lon: -122.6 }

function headingToHazard(): number {
  const dLat = DEMO_HAZARD.lat - DEMO_VESSEL.lat
  const dLon = DEMO_HAZARD.lon - DEMO_VESSEL.lon
  return (Math.atan2(dLon, dLat) * 180) / Math.PI
}

function buildAdvisoryRequest(riskTier: FusionResult['overallRisk']): NavigationAdvisoryRequest {
  return {
    vessel_lat: DEMO_VESSEL.lat,
    vessel_lon: DEMO_VESSEL.lon,
    vessel_heading_deg: headingToHazard(),
    hazard_center_lat: DEMO_HAZARD.lat,
    hazard_center_lon: DEMO_HAZARD.lon,
    hazard_radius_km: DEMO_HAZARD.radiusKm,
    safety_margin: 1.2,
    risk_tier: riskTier,
  }
}

function toAdvisoryPayload(a: NavigationAdvisoryResult): NavigationAdvisoryPayload {
  return {
    course_clear: a.courseClear,
    hazard_detected: a.hazardDetected,
    message: a.message,
    recommended_heading_deg: a.recommendedHeadingDeg,
    course_alteration_deg: a.courseAlterationDeg,
    alteration_direction: a.alterationDirection,
    distance_to_hazard_km: a.distanceToHazardKm,
  }
}

interface DemoState {
  result: FusionResult
  advisory: NavigationAdvisoryResult | null
  command: CommandOut | null
}

/**
 * End-to-end Sprint 6 demo: SIMULATE ROGUE WAVE runs the real fusion engine on
 * a storm scenario, computes the navigation advisory from deterministic
 * route/hazard geometry, and dispatches a hardware command. The full chain is
 * exercised with real backend services — no client-side fabrication.
 */
export function HardwareDemoPanel() {
  const [state, setState] = useState<DemoState | null>(null)

  const fusionMutation = useMutation({
    mutationFn: (input: FusionPredictRequest) =>
      apiClient.post<FusionResult>('/api/v1/fusion/predict', input),
  })
  const advisoryMutation = useMutation({
    mutationFn: (req: NavigationAdvisoryRequest) =>
      apiClient.post<NavigationAdvisoryResult>('/api/v1/navigation/advisory', req),
  })
  const commandMutation = useMutation({
    mutationFn: (payload: unknown) =>
      apiClient.post<CommandOut>('/api/v1/hardware/command', payload),
  })

  const busy = fusionMutation.isPending || advisoryMutation.isPending || commandMutation.isPending

  async function runScenario(tier: 'storm' | 'calm') {
    const input: FusionPredictRequest = {
      wave: tier === 'storm' ? WAVE_SCENARIOS.Storm : WAVE_SCENARIOS.Calm,
      geomagnetic: tier === 'storm' ? GEOMAGNETIC_SCENARIOS.Storm : GEOMAGNETIC_SCENARIOS.Calm,
      communication:
        tier === 'storm' ? COMMUNICATION_SCENARIOS.Storm : COMMUNICATION_SCENARIOS.Calm,
    }
    const result = await fusionMutation.mutateAsync(input)
    let advisory: NavigationAdvisoryResult | null = null
    let command: CommandOut | null = null

    if (tier === 'storm') {
      advisory = await advisoryMutation.mutateAsync(buildAdvisoryRequest(result.overallRisk))
      command = await commandMutation.mutateAsync({
        device_id: HARDWARE_DEVICE_ID,
        risk_tier: result.overallRisk,
        source: 'demo',
        nav_advisory: toAdvisoryPayload(advisory),
      })
    }
    setState({ result, advisory, command })
  }

  const highRisk = state?.result.overallRisk === 'HIGH' || state?.result.overallRisk === 'CRITICAL'

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm font-medium text-white">End-to-End Demo</p>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              speak(
                'Ocean Sentinel: Conditions are safe. Vessel operation is normal.',
              )
              void runScenario('calm')
            }}
            className="rounded-md border border-abyss-600 px-3 py-1.5 text-xs font-medium text-mist-300 transition-colors hover:border-signal-500/60 hover:text-signal-400 disabled:opacity-50"
          >
            NORMAL OPERATION
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              speak(
                'Alert: Critical maritime risk detected. Immediate caution required.',
              )
              void runScenario('storm')
            }}
            className="rounded-md bg-critical-500/15 px-3 py-1.5 text-xs font-semibold text-critical-400 transition-colors hover:bg-critical-500/25 disabled:opacity-50"
          >
            SIMULATE ROGUE WAVE
          </button>
        </div>
      </div>

      {busy && <Loading size="sm" label="Running real fusion engine..." />}

      {state && !busy && (
        <div className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-2 rounded-lg border border-abyss-700/60 bg-abyss-900/40 p-3">
              <p className="text-[10px] uppercase tracking-widest text-mist-600">Fusion Engine</p>
              <div className="flex items-baseline gap-2">
                <span className={highRisk ? 'text-critical-400' : 'text-signal-400'}>
                  {state.result.overallRisk}
                </span>
                <span className="text-xs text-mist-500">
                  score {state.result.riskScore.toFixed(2)}
                </span>
              </div>
              <ConfidenceBar value={state.result.overallConfidence} label="confidence" />
            </div>
            <div className="flex flex-col gap-2 rounded-lg border border-abyss-700/60 bg-abyss-900/40 p-3">
              <p className="text-[10px] uppercase tracking-widest text-mist-600">
                Hardware Command
              </p>
              {state.command ? (
                <>
                  <span
                    className={
                      state.command.command === 'CRITICAL' ? 'text-critical-400' : 'text-signal-400'
                    }
                  >
                    {state.command.command}
                  </span>
                  <span className="text-xs text-mist-500">
                    #{state.command.commandId} sent to ESP32
                  </span>
                </>
              ) : (
                <span className="text-signal-400">SAFE</span>
              )}
            </div>
          </div>

          {state.advisory && (
            <div className="rounded-lg border border-warning-500/25 bg-warning-500/5 p-3 text-sm">
              <p className="text-[10px] uppercase tracking-widest text-warning-400">
                Navigation Decision Support
              </p>
              <p className="mt-1 text-mist-200">{state.advisory.message}</p>
              <p className="mt-1 text-[10px] text-mist-500">
                Deterministic route/hazard geometry - not an AI forecast.
              </p>
            </div>
          )}
        </div>
      )}

      <p className="text-[10px] leading-relaxed text-mist-600">
        Demo vessel heading toward the 46042 wave buoy zone. Each run executes a real
        /fusion/predict, computes the advisory, and dispatches a physical command.
      </p>
    </Card>
  )
}
