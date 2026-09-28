import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { NumberField } from '@/components/ui/NumberField'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Loading } from '@/components/ui/Loading'
import { apiClient } from '@/lib/apiClient'
import type {
  WaveLivePredictionResponse,
  WavePredictionRequest,
  WavePredictionResponse,
} from '@/types/ai'

const DEFAULT_INPUT: WavePredictionRequest = {
  wave_height_m: 2.5,
  dominant_wave_period_s: 9.0,
  wind_speed_mps: 10.0,
  atmospheric_pressure_hpa: 1013.0,
  wave_height_rolling_mean_m: 2.2,
  wave_height_rolling_std_m: 0.3,
  wave_energy: 3.5,
  pressure_trend_hpa_per_hr: 0.0,
  wind_trend_mps_per_hr: 0.0,
}

const FIELD_LABELS: Record<keyof WavePredictionRequest, string> = {
  wave_height_m: 'Wave Height (m)',
  dominant_wave_period_s: 'Dominant Period (s)',
  wind_speed_mps: 'Wind Speed (m/s)',
  atmospheric_pressure_hpa: 'Pressure (hPa)',
  wave_height_rolling_mean_m: 'Rolling Mean Wave Ht (m)',
  wave_height_rolling_std_m: 'Rolling Std Wave Ht (m)',
  wave_energy: 'Wave Energy',
  pressure_trend_hpa_per_hr: 'Pressure Trend (hPa/hr)',
  wind_trend_mps_per_hr: 'Wind Trend (m/s/hr)',
}

/** Wave AI testing page with manual/test and stored NOAA live-data modes. */
export function WaveAIPage() {
  const [mode, setMode] = useState<'manual' | 'live'>('manual')
  const [input, setInput] = useState<WavePredictionRequest>(DEFAULT_INPUT)

  const manualMutation = useMutation({
    mutationFn: (payload: WavePredictionRequest) =>
      apiClient.post<WavePredictionResponse>('/api/v1/predict/wave', payload),
  })

  const liveMutation = useMutation({
    mutationFn: () =>
      apiClient.post<WaveLivePredictionResponse>('/api/v1/predict/wave/live', {}),
  })

  const activeMutation = mode === 'manual' ? manualMutation : liveMutation
  const result = activeMutation.data

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Wave AI</h1>
        <p className="text-sm text-mist-500">
          Test the Wave Intelligence Engine using manual values or stored NOAA-NDBC data
        </p>
      </div>

      <div className="flex gap-2 rounded-md border border-mist-800 bg-mist-950/40 p-1">
        <button
          type="button"
          onClick={() => {
            setMode('manual')
            manualMutation.reset()
            liveMutation.reset()
          }}
          className={`flex-1 rounded px-3 py-2 text-sm font-medium transition-colors ${
            mode === 'manual'
              ? 'bg-signal-500/15 text-signal-400'
              : 'text-mist-500 hover:text-mist-300'
          }`}
        >
          Manual / Test
        </button>

        <button
          type="button"
          onClick={() => {
            setMode('live')
            manualMutation.reset()
            liveMutation.reset()
          }}
          className={`flex-1 rounded px-3 py-2 text-sm font-medium transition-colors ${
            mode === 'live'
              ? 'bg-signal-500/15 text-signal-400'
              : 'text-mist-500 hover:text-mist-300'
          }`}
        >
          Live NOAA
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {mode === 'manual' ? (
          <Card>
            <p className="mb-4 text-sm font-medium text-white">Sensor Values</p>

            <div className="grid grid-cols-2 gap-3">
              {(Object.keys(DEFAULT_INPUT) as (keyof WavePredictionRequest)[]).map((key) => (
                <NumberField
                  key={key}
                  label={FIELD_LABELS[key]}
                  value={input[key]}
                  onChange={(v) => setInput((prev) => ({ ...prev, [key]: v }))}
                />
              ))}
            </div>

            <button
              type="button"
              onClick={() => manualMutation.mutate(input)}
              disabled={manualMutation.isPending}
              className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
            >
              {manualMutation.isPending ? 'Running inference…' : 'Run Inference'}
            </button>
          </Card>
        ) : (
          <Card>
            <p className="mb-4 text-sm font-medium text-white">NOAA-NDBC Live Data</p>

            <div className="flex flex-col gap-3 text-sm text-mist-400">
              <div className="flex justify-between gap-4">
                <span>Station</span>
                <span className="text-right text-white">Monterey Bay (46042)</span>
              </div>

              <div className="flex justify-between gap-4">
                <span>Source</span>
                <span className="text-right text-white">NOAA-NDBC</span>
              </div>

              <p className="text-xs text-mist-500">
                Uses the newest complete real NOAA observation already stored by the
                automatic ingestion pipeline. No fixture data is used.
              </p>
            </div>

            <button
              type="button"
              onClick={() => liveMutation.mutate()}
              disabled={liveMutation.isPending}
              className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
            >
              {liveMutation.isPending ? 'Fetching live data…' : 'Run Live NOAA Inference'}
            </button>
          </Card>
        )}

        <Card>
          <p className="mb-4 text-sm font-medium text-white">Result</p>

          {activeMutation.isPending && <Loading label="Running model" />}

          {activeMutation.isError && (
            <p className="text-sm text-critical-400">
              Prediction failed — no complete NOAA observation may be available, or the
              backend/model may be unavailable.
            </p>
          )}

          {result && (
            <div className="flex flex-col gap-4">
              {'dataStatus' in result && (
                <div className="rounded-md border border-mist-800 bg-mist-950/40 p-3">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium text-white">
                        {result.stationName} ({result.stationCode})
                      </p>
                      <p className="text-xs text-mist-500">{result.source}</p>
                    </div>

                    <StatusBadge
                      passed={result.dataStatus === 'fresh'}
                      label={result.dataStatus === 'fresh' ? 'LIVE' : 'STALE'}
                    />
                  </div>

                  <div className="mt-3 grid grid-cols-1 gap-1 text-xs text-mist-400">
                    <span>
                      Observation:{' '}
                      {new Date(result.observationTimestamp).toLocaleString()}
                    </span>
                    <span>
                      Data age: {(result.dataAgeSeconds / 3600).toFixed(1)} hours
                    </span>
                  </div>

                  {result.dataStatus === 'stale' && (
                    <p className="mt-3 rounded-md border border-warning-500/30 bg-warning-500/5 p-2 text-xs text-warning-400">
                      NOAA data is older than the {result.freshnessThresholdSeconds / 3600}-hour
                      freshness threshold. The prediction is still shown, but this observation
                      should not be treated as real-time data.
                    </p>
                  )}
                </div>
              )}

              <div className="flex items-center gap-2">
                <StatusBadge
                  passed={!result.isAnomaly}
                  label={result.isAnomaly ? 'ANOMALY' : 'NOMINAL'}
                />

                {result.isPreliminary && (
                  <StatusBadge passed={false} label="preliminary" />
                )}
              </div>

              <ConfidenceBar value={result.confidence} label="Confidence" />

              <div className="grid grid-cols-2 gap-3 text-xs text-mist-400">
                <span>Anomaly score: {result.anomalyScore.toFixed(4)}</span>
                <span>Latency: {result.processingTimeMs.toFixed(1)}ms</span>
                <span className="col-span-2">
                  Model version: {result.modelVersion}
                </span>
              </div>

              {result.preliminaryNote && (
                <p className="rounded-md border border-warning-500/30 bg-warning-500/5 p-2 text-xs text-warning-400">
                  {result.preliminaryNote}
                </p>
              )}

              <div>
                <p className="mb-2 text-xs font-medium uppercase tracking-wide text-mist-500">
                  Top Contributing Features (SHAP)
                </p>

                <ul className="flex flex-col gap-1">
                  {result.topContributingFeatures.map((f) => (
                    <li
                      key={f.feature}
                      className="flex justify-between text-xs text-mist-400"
                    >
                      <span>{f.feature}</span>
                      <span
                        className={
                          f.contribution < 0
                            ? 'text-critical-400'
                            : 'text-signal-400'
                        }
                      >
                        {f.contribution.toFixed(4)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {!result &&
            !activeMutation.isPending &&
            !activeMutation.isError && (
              <p className="text-sm text-mist-500">
                {mode === 'live'
                  ? 'Run Live NOAA Inference to use the latest stored NOAA observation.'
                  : 'Submit values to run inference.'}
              </p>
            )}
        </Card>
      </div>
    </div>
  )
}
