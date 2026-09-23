import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { RiskGauge } from '@/components/ui/RiskGauge'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { NumberField } from '@/components/ui/NumberField'
import { ScenarioButtons } from '@/components/ui/ScenarioButtons'
import { Loading } from '@/components/ui/Loading'
import { speakForRisk } from '@/hooks/useVoiceAlerts'
import { apiClient } from '@/lib/apiClient'
import { PacketLossVisualization } from '@/components/hardware/PacketLossVisualization'
import {
  ClassificationEvidencePanel,
  ModuleClassification,
} from '@/components/fusion/ClassificationEvidence'
import { classifyBeaufort, classifyKp, classifySeaState } from '@/lib/classifications'
import type { PacketLossStats } from '@/types/hardware'
import type { FusionPredictRequest, FusionResult } from '@/types/fusion'

import {
  WAVE_SCENARIOS,
  GEOMAGNETIC_SCENARIOS,
  COMMUNICATION_SCENARIOS,
  SCENARIO_LEVELS,
  type ScenarioLevel,
} from '@/lib/fusionScenarios'

const WAVE_DEFAULTS = WAVE_SCENARIOS.Calm
const GEOMAGNETIC_DEFAULTS = GEOMAGNETIC_SCENARIOS.Calm
const COMMUNICATION_DEFAULTS = COMMUNICATION_SCENARIOS.Calm

const TREND_ARROW: Record<FusionResult['riskTrend'], string> = {
  improving: '↓ Improving',
  stable: '→ Stable',
  worsening: '↑ Worsening',
}

const MODULE_LABELS: Record<string, string> = {
  wave: 'Wave',
  geomagnetic: 'Geomagnetic',
  communication: 'Communication',
  cv: 'Computer Vision',
}

const CONSISTENCY_LABELS: Record<
  FusionResult['consistency']['consistencyLevel'],
  string
> = {
  HIGH: 'High',
  MODERATE: 'Moderate',
  LOW: 'Low',
  INSUFFICIENT_DATA: 'Insufficient Data',
}

/**
 * Fusion Intelligence dashboard — combines available AI engine outputs into
 * one maritime risk assessment via weighted confidence fusion.
 */
export function FusionDashboardPage() {
  const [includeWave, setIncludeWave] = useState(true)
  const [includeGeomagnetic, setIncludeGeomagnetic] = useState(true)
  const [includeCommunication, setIncludeCommunication] = useState(true)
  const [wave, setWave] = useState(WAVE_DEFAULTS)
  const [geomagnetic, setGeomagnetic] = useState(GEOMAGNETIC_DEFAULTS)
  const [communication, setCommunication] = useState(COMMUNICATION_DEFAULTS)

  const mutation = useMutation({
    mutationFn: (payload: FusionPredictRequest) =>
      apiClient.post<FusionResult>('/api/v1/fusion/predict', payload),
    onSuccess: (result) => {
      speakForRisk(result.overallRisk)
    },
  })

  const historyQuery = useQuery({
    queryKey: ['fusion-history'],
    queryFn: () =>
      apiClient.get<FusionResult[]>('/api/v1/fusion/history', { limit: 10 }),
    enabled: !!mutation.data,
  })

  // LIVE communication stats — same query key as the Communication Module
  // below, so one poll feeds both. Never derived from the demo input fields.
  const liveStatsQuery = useQuery({
    queryKey: ['packet-loss', 'esp32-001'],
    queryFn: () =>
      apiClient.get<PacketLossStats>('/api/v1/hardware/packet-loss', {
        device_id: 'esp32-001',
        window: 60,
      }),
    refetchInterval: 2_000,
  })

  function runFusion(): void {
    mutation.mutate({
      wave: includeWave ? wave : null,
      geomagnetic: includeGeomagnetic ? geomagnetic : null,
      communication: includeCommunication ? communication : null,
      cv_image_base64: null,
    })
  }

  const result = mutation.data

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Fusion Intelligence</h1>
        <p className="text-sm text-mist-500">
          Unified maritime risk assessment — weighted confidence fusion across available AI engines
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Input panel */}
        <Card className="xl:col-span-1">
          <div className="mb-4 flex items-center gap-2">
            <p className="text-sm font-medium text-white">Simulated Sensor Input</p>
            <span className="rounded border border-warning-600/30 bg-warning-500/10 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-warning-400">
              Demo input
            </span>
          </div>

          <div className="mb-4">
            <label className="flex items-center gap-2 text-xs text-mist-400">
              <input
                type="checkbox"
                checked={includeWave}
                onChange={(e) => setIncludeWave(e.target.checked)}
              />
              Wave module
            </label>

            {includeWave && (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <NumberField
                  label="Wave Height (m)"
                  value={wave.wave_height_m}
                  onChange={(v) => setWave((p) => ({ ...p, wave_height_m: v }))}
                />
                <NumberField
                  label="Wind Speed (m/s)"
                  value={wave.wind_speed_mps}
                  onChange={(v) => setWave((p) => ({ ...p, wind_speed_mps: v }))}
                />
              </div>
            )}

            {includeWave && (
              <ScenarioButtons
                levels={SCENARIO_LEVELS}
                onSelect={(level: ScenarioLevel) => setWave(WAVE_SCENARIOS[level])}
              />
            )}

            {includeWave && (
              <>
                <ModuleClassification
                  moduleLabel="WMO sea state"
                  valueText={`${wave.wave_height_m.toFixed(2)} m`}
                  evidence={classifySeaState(wave.wave_height_m).evidence}
                />
                <ModuleClassification
                  moduleLabel="Beaufort force"
                  valueText={`${wave.wind_speed_mps.toFixed(1)} m/s`}
                  evidence={classifyBeaufort(wave.wind_speed_mps).evidence}
                />
              </>
            )}
          </div>

          <div className="mb-4">
            <label className="flex items-center gap-2 text-xs text-mist-400">
              <input
                type="checkbox"
                checked={includeGeomagnetic}
                onChange={(e) => setIncludeGeomagnetic(e.target.checked)}
              />
              Geomagnetic module
            </label>

            {includeGeomagnetic && (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <NumberField
                  label="Kp Index"
                  value={geomagnetic.kp_index}
                  onChange={(v) => setGeomagnetic((p) => ({ ...p, kp_index: v }))}
                />
                <NumberField
                  label="Intensity (nT)"
                  value={geomagnetic.magnetic_intensity_nt}
                  onChange={(v) =>
                    setGeomagnetic((p) => ({
                      ...p,
                      magnetic_intensity_nt: v,
                    }))
                  }
                />
              </div>
            )}

            {includeGeomagnetic && (
              <ScenarioButtons
                levels={SCENARIO_LEVELS}
                onSelect={(level: ScenarioLevel) =>
                  setGeomagnetic(GEOMAGNETIC_SCENARIOS[level])
                }
              />
            )}

            {includeGeomagnetic && (
              <ModuleClassification
                moduleLabel="Kp activity"
                valueText={`Kp ${geomagnetic.kp_index.toFixed(1)}`}
                evidence={classifyKp(geomagnetic.kp_index).evidence}
              />
            )}
          </div>

          <div className="mb-4">
            <label className="flex items-center gap-2 text-xs text-mist-400">
              <input
                type="checkbox"
                checked={includeCommunication}
                onChange={(e) => setIncludeCommunication(e.target.checked)}
              />
              Communication module
            </label>

            {includeCommunication && (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <NumberField
                  label="Packet Loss (%)"
                  value={communication.packet_loss_pct}
                  onChange={(v) =>
                    setCommunication((p) => ({
                      ...p,
                      packet_loss_pct: v,
                    }))
                  }
                />
                <NumberField
                  label="Reliability Score"
                  value={communication.reliability_score}
                  onChange={(v) =>
                    setCommunication((p) => ({
                      ...p,
                      reliability_score: v,
                    }))
                  }
                />
              </div>
            )}

            {includeCommunication && (
              <ScenarioButtons
                levels={SCENARIO_LEVELS}
                onSelect={(level: ScenarioLevel) =>
                  setCommunication(COMMUNICATION_SCENARIOS[level])
                }
              />
            )}

            {includeCommunication && (
              <p className="mt-2 rounded-lg border border-abyss-600/40 bg-abyss-900/40 p-2 text-[10px] leading-relaxed text-mist-500">
                These values feed the fusion engine only. The live communication status is always
                computed from real ESP32 packets — see the LIVE module below.
              </p>
            )}
          </div>

          <p className="mb-3 text-xs text-mist-500">
            CV module omitted here (needs an image upload — see Computer Vision AI) — the fusion
            engine handles a missing module gracefully, which this demonstrates.
          </p>

          <button
            type="button"
            onClick={runFusion}
            disabled={mutation.isPending}
            className="w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {mutation.isPending ? 'Running fusion…' : 'Run Fusion Prediction'}
          </button>
        </Card>

        {/* Risk gauge */}
        <Card className="flex flex-col items-center xl:col-span-1">
          <p className="mb-4 self-start text-sm font-medium text-white">
            Overall Maritime Risk
          </p>

          {mutation.isPending && <Loading label="Fusing engine outputs" />}

          {result && (
            <>
              <RiskGauge
                riskScore={result.riskScore}
                riskTier={result.overallRisk}
              />

              <div className="mt-2 flex flex-col items-center gap-2">
                <span className="text-xs text-mist-400">
                  {TREND_ARROW[result.riskTrend]}
                </span>

                <div className="w-48">
                  <ConfidenceBar
                    value={result.overallConfidence}
                    label="Overall Confidence"
                  />
                </div>
              </div>
            </>
          )}

          {!result && !mutation.isPending && (
            <p className="py-10 text-sm text-mist-500">
              Run a prediction to see the risk gauge.
            </p>
          )}
        </Card>

        {/* Contribution breakdown */}
        <Card className="xl:col-span-1">
          <p className="mb-4 text-sm font-medium text-white">
            Module Contribution
          </p>

          {result ? (
            <div className="flex flex-col gap-3">
              {Object.entries(result.contributingFactors).map(([module, pct]) => (
                <ConfidenceBar
                  key={module}
                  value={pct / 100}
                  label={MODULE_LABELS[module] ?? module}
                />
              ))}

              {result.moduleDetails
                .filter((m) => !m.available)
                .map((m) => (
                  <p
                    key={m.module}
                    className="text-xs text-mist-600"
                  >
                    {MODULE_LABELS[m.module] ?? m.module}: unavailable
                    {m.unavailable_reason
                      ? ` (${m.unavailable_reason})`
                      : ''}
                  </p>
                ))}
            </div>
          ) : (
            <p className="text-sm text-mist-500">
              No prediction yet.
            </p>
          )}
        </Card>
      </div>

      {/* Classification evidence */}
      <Card>
        <ClassificationEvidencePanel
          waveHeightM={includeWave ? wave.wave_height_m : null}
          windMps={includeWave ? wave.wind_speed_mps : null}
          kpIndex={includeGeomagnetic ? geomagnetic.kp_index : null}
          liveStats={liveStatsQuery.data ?? null}
        />
      </Card>

      {/* Live Communication Module */}
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <p className="text-sm font-semibold text-white">
                COMMUNICATION MODULE
              </p>
              <span className="rounded border border-signal-600/30 bg-signal-500/10 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-widest text-signal-400">
                LIVE
              </span>
            </div>

            <p className="mt-0.5 text-[11px] text-mist-500">
              Real-time communication integrity from the physical ESP32 telemetry stream
            </p>
          </div>
        </div>

        <PacketLossVisualization />
      </Card>

      {result && (
        <>
          {/* Cross-modal consistency */}
          <Card>
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-white">
                  Cross-Modal Consistency
                </p>
                <p className="mt-0.5 text-[11px] text-mist-500">
                  Agreement between the available AI module risk estimates
                </p>
              </div>

              <span className="rounded border border-abyss-600/50 bg-abyss-900/60 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-mist-300">
                {CONSISTENCY_LABELS[result.consistency.consistencyLevel]}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className="rounded-lg border border-abyss-600/50 p-3">
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Consistency Score
                </p>
                <p className="mt-1 text-xl font-semibold text-white">
                  {Math.round(result.consistency.consistencyScore * 100)}%
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/50 p-3">
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Risk Range
                </p>
                <p className="mt-1 text-xl font-semibold text-white">
                  {result.consistency.riskScoreRange.toFixed(2)}
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/50 p-3">
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Std. Deviation
                </p>
                <p className="mt-1 text-xl font-semibold text-white">
                  {result.consistency.standardDeviation.toFixed(2)}
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/50 p-3">
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Modules
                </p>
                <p className="mt-1 text-xl font-semibold text-white">
                  {result.consistency.availableModules.length}
                </p>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Available Modules
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {result.consistency.availableModules.length > 0 ? (
                    result.consistency.availableModules.map((module) => (
                      <span
                        key={module}
                        className="rounded-md border border-abyss-600/50 px-2 py-1 text-[10px] text-mist-300"
                      >
                        {MODULE_LABELS[module] ?? module}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-mist-600">
                      No module risk scores available
                    </span>
                  )}
                </div>
              </div>

              <div>
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Highest / Lowest Risk
                </p>
                <div className="mt-2 flex flex-col gap-1 text-xs text-mist-300">
                  <span>
                    Highest:{' '}
                    <span className="text-white">
                      {result.consistency.highestRiskModule
                        ? MODULE_LABELS[result.consistency.highestRiskModule] ??
                          result.consistency.highestRiskModule
                        : '—'}
                    </span>
                  </span>
                  <span>
                    Lowest:{' '}
                    <span className="text-white">
                      {result.consistency.lowestRiskModule
                        ? MODULE_LABELS[result.consistency.lowestRiskModule] ??
                          result.consistency.lowestRiskModule
                        : '—'}
                    </span>
                  </span>
                </div>
              </div>

              <div>
                <p className="text-[10px] uppercase tracking-wide text-mist-600">
                  Disagreement
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {result.consistency.disagreementModules.length > 0 ? (
                    result.consistency.disagreementModules.map((module) => (
                      <span
                        key={module}
                        className="rounded-md border border-warning-600/30 bg-warning-500/10 px-2 py-1 text-[10px] text-warning-400"
                      >
                        {MODULE_LABELS[module] ?? module}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-mist-600">
                      No significant disagreement
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="mt-4">
              <p className="mb-2 text-[10px] uppercase tracking-wide text-mist-600">
                Module Risk Scores
              </p>

              <div className="flex flex-col gap-2">
                {result.consistency.availableModules.map((module) => {
                  const score = result.consistency.riskScores[module]

                  return (
                    <div
                      key={module}
                      className="flex items-center gap-3"
                    >
                      <span className="w-28 text-xs text-mist-400">
                        {MODULE_LABELS[module] ?? module}
                      </span>

                      <div className="flex-1">
                        <ConfidenceBar
                          value={score ?? 0}
                          label=""
                        />
                      </div>

                      <span className="w-10 text-right text-xs text-mist-300">
                        {score != null
                          ? Math.round(score * 100)
                          : '—'}
                      </span>
                    </div>
                  )
                })}
              </div>
            </div>

            <p className="mt-4 text-[10px] leading-relaxed text-mist-600">
              Consistency is calculated from the available module risk scores.
              It describes cross-modal agreement and does not modify the Fusion
              Engine risk score.
            </p>
          </Card>

          {/* Explainability */}
          <Card>
            <p className="mb-3 text-sm font-medium text-white">
              Explainability
            </p>

            <ul className="flex flex-col gap-1.5">
              {result.reasoning.map((line, i) => (
                <li
                  key={i}
                  className="text-xs text-mist-400"
                >
                  {line}
                </li>
              ))}
            </ul>
          </Card>

          {/* Risk Timeline */}
          <Card>
            <p className="mb-3 text-sm font-medium text-white">
              Risk Timeline
            </p>

            <div className="grid grid-cols-5 gap-3">
              {result.riskTimeline.map((point) => (
                <div
                  key={point.horizon}
                  className="flex flex-col items-center gap-1 rounded-lg border border-abyss-600/50 p-3"
                >
                  <span className="text-[10px] uppercase tracking-wide text-mist-500">
                    {point.horizon}
                  </span>

                  <span className="text-lg font-semibold text-white">
                    {Math.round(point.risk_score * 100)}
                  </span>

                  <StatusBadge
                    passed={
                      point.risk_tier === 'SAFE' ||
                      point.risk_tier === 'LOW'
                    }
                    label={point.risk_tier}
                  />

                  <span className="text-[10px] text-mist-600">
                    {Math.round(point.confidence * 100)}% conf.
                  </span>
                </div>
              ))}
            </div>

            <p className="mt-3 text-xs text-mist-600">
              Timeline is a documented heuristic projection (persistence with
              decaying confidence toward a neutral baseline) — none of the four
              engines perform trained time-series forecasting yet. See
              docs/fusion-engine.md.
            </p>
          </Card>

          {/* Recent Fusion Predictions */}
          <Card>
            <p className="mb-3 text-sm font-medium text-white">
              Recent Fusion Predictions
            </p>

            {historyQuery.data && historyQuery.data.length > 0 ? (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="text-mist-500">
                    <th className="py-1 pr-3">Timestamp</th>
                    <th className="py-1 pr-3">Risk</th>
                    <th className="py-1 pr-3">Confidence</th>
                    <th className="py-1">Trend</th>
                  </tr>
                </thead>

                <tbody>
                  {historyQuery.data.map((h, i) => (
                    <tr
                      key={i}
                      className="text-mist-400"
                    >
                      <td className="py-1 pr-3">
                        {new Date(h.predictionTimestamp).toISOString()}
                      </td>
                      <td className="py-1 pr-3">
                        {h.overallRisk}
                      </td>
                      <td className="py-1 pr-3">
                        {Math.round(h.overallConfidence * 100)}%
                      </td>
                      <td className="py-1">
                        {h.riskTrend}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-mist-500">
                No history yet.
              </p>
            )}
          </Card>
        </>
      )}
    </div>
  )
}