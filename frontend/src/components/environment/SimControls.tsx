import { useMutation } from '@tanstack/react-query'
import { useSim } from './SimContext'
import { HAZARD_PRESET_LIST, HAZARD_SCENARIOS } from '@/lib/hazardPresets'
import { speak, VOICE_MESSAGES } from '@/hooks/useVoiceAlerts'
import { apiClient } from '@/lib/apiClient'
import type { HazardPreset } from '@/lib/hazardPresets'
import { HARDWARE_DEVICE_ID, type CommandOut } from '@/types/hardware'
import type { MaritimeRisk } from '@/types/fusion'

const PRESET_VOICE_MESSAGES: Record<HazardPreset, string> = {
  none: VOICE_MESSAGES.SAFE,
  ahead: 'Alert. Obstacle ahead. The current route approaches a hazard zone.',
  left: 'Alert. Obstacle to port. Alter course to starboard.',
  right: 'Alert. Obstacle to starboard. Alter course to port.',
  multiple: 'Critical alert. Multiple obstacles detected. Immediate route planning required.',
}

const PRESET_HARDWARE_RISK: Record<HazardPreset, MaritimeRisk> = {
  none: 'SAFE',
  ahead: 'HIGH',
  left: 'MODERATE',
  right: 'MODERATE',
  multiple: 'CRITICAL',
}

const RISK_STYLES: Record<string, string> = {
  SAFE: 'bg-signal-500/10 text-signal-400 border-signal-500/30',
  MODERATE: 'bg-warning-500/10 text-warning-400 border-warning-500/30',
  HIGH: 'bg-warning-500/15 text-warning-400 border-warning-500/40',
  CRITICAL: 'bg-critical-500/10 text-critical-400 border-critical-500/30',
}

const RISK_DOTS: Record<string, string> = {
  SAFE: 'bg-signal-500',
  MODERATE: 'bg-warning-500',
  HIGH: 'bg-warning-500',
  CRITICAL: 'bg-critical-500',
}

export function SimControls() {
  const { preset, setPreset, reset, navigation } = useSim()
  const {
    risk,
    hazardDistance,
    routeClearance,
    explanation,
    recommendedHeading,
    recommendedRoute,
  } = navigation
  const hardwareMutation = useMutation({
    mutationFn: (riskTier: MaritimeRisk) =>
      apiClient.post<CommandOut>('/api/v1/hardware/command', {
        device_id: HARDWARE_DEVICE_ID,
        risk_tier: riskTier,
        source: 'manual',
      }),
  })

  function dispatchHardwareAlert(riskTier: MaritimeRisk): void {
    hardwareMutation.mutate(riskTier)
  }

  return (
    <div className="flex flex-col gap-3">
      {/* Risk status banner */}
      <div className={`rounded-lg border p-3 ${RISK_STYLES[risk]}`}>
        <div className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${RISK_DOTS[risk]}`} />
          <span className="text-xs font-bold uppercase tracking-widest">
            {risk === 'SAFE'
              ? 'Route Clear'
              : risk === 'MODERATE'
                ? 'Hazard Advisory'
                : risk === 'HIGH'
                  ? 'Route Unsafe'
                  : 'Immediate Danger'}
          </span>
        </div>
        <p className="mt-1.5 text-[11px] leading-relaxed text-mist-400">{explanation}</p>
        {risk !== 'SAFE' && (
          <div className="mt-2 grid grid-cols-2 gap-2 font-mono text-[10px]">
            <div>
              <span className="text-mist-500">HAZARD DIST</span>
              <p className="text-white">
                {hazardDistance < Infinity ? `${Math.round(hazardDistance)}m` : '—'}
              </p>
            </div>
            <div>
              <span className="text-mist-500">CLEARANCE</span>
              <p className="text-white">
                {routeClearance < Infinity ? `${Math.round(routeClearance)}m` : '—'}
              </p>
            </div>
            <div>
              <span className="text-mist-500">SAFE ROUTE</span>
              <p className="text-white">
                {recommendedRoute ? `${Math.round(recommendedRoute.distance)}m` : 'NOT FOUND'}
              </p>
            </div>
            <div>
              <span className="text-mist-500">NEW HEADING</span>
              <p className="text-white">
                {recommendedHeading != null ? `${Math.round(recommendedHeading)}°` : '—'}
              </p>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-lg border border-abyss-600/40 bg-abyss-900/40 p-3">
        <p className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
          Decision Explanation
        </p>
        <div className="mt-2 grid gap-1 font-mono text-[10px] text-mist-300 sm:grid-cols-5">
          {[
            ['INPUTS', preset === 'none' ? 'No simulated hazard' : HAZARD_SCENARIOS[preset].label],
            ['RISK', risk],
            ['HAZARD', hazardDistance < Infinity ? `${Math.round(hazardDistance)}m` : 'None'],
            [
              'ROUTE',
              recommendedRoute ? 'Alternative ready' : risk === 'SAFE' ? 'Clear' : 'No safe route',
            ],
            ['ACTION', PRESET_HARDWARE_RISK[preset]],
          ].map(([label, value], index) => (
            <div key={label} className="flex items-center gap-1 sm:flex-col sm:items-start">
              {index > 0 && <span className="text-mist-600 sm:hidden">→</span>}
              <span className="text-[8px] tracking-widest text-mist-600">{label}</span>
              <span className="text-white">{value}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Simulation controls */}
      <div>
        <p className="mb-1.5 text-[9px] font-semibold uppercase tracking-widest text-mist-500">
          Simulation Controls
        </p>
        <div className="flex flex-wrap gap-1.5">
          {HAZARD_PRESET_LIST.map((p) => (
            <button
              key={p}
              type="button"
              aria-pressed={preset === p}
              disabled={hardwareMutation.isPending}
              onClick={() => {
                speak(PRESET_VOICE_MESSAGES[p])
                setPreset(p, true)
                dispatchHardwareAlert(PRESET_HARDWARE_RISK[p])
              }}
              className={`rounded-md border px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-wider transition-colors ${
                preset === p
                  ? 'border-signal-500/50 bg-signal-500/15 text-signal-400'
                  : 'border-abyss-600/40 bg-abyss-900/50 text-mist-400 hover:border-abyss-600 hover:text-white'
              }`}
            >
              {HAZARD_SCENARIOS[p].label}
            </button>
          ))}
          <button
            type="button"
            disabled={hardwareMutation.isPending}
            onClick={() => {
              speak(VOICE_MESSAGES.SAFE)
              reset()
              dispatchHardwareAlert('SAFE')
            }}
            className="rounded-md border border-abyss-600/40 bg-abyss-900/50 px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-mist-400 transition-colors hover:border-abyss-600 hover:text-white"
          >
            Reset
          </button>
        </div>
        {hardwareMutation.isError && (
          <p aria-live="polite" className="mt-2 text-[10px] text-critical-400">
            Physical alert command failed. Check the backend and ESP32 connection.
          </p>
        )}
        {hardwareMutation.isSuccess && (
          <p aria-live="polite" className="mt-2 text-[10px] text-signal-400">
            Physical alert acknowledged by the backend; awaiting ESP32 application status.
          </p>
        )}
      </div>
    </div>
  )
}
