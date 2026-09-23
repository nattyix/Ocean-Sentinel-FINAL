import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { NumberField } from '@/components/ui/NumberField'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Loading } from '@/components/ui/Loading'
import { apiClient } from '@/lib/apiClient'
import type { WavePredictionRequest, WavePredictionResponse } from '@/types/ai'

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

/** Sprint 3 AI testing page — for development/verification, not final UI. */
export function WaveAIPage() {
  const [input, setInput] = useState<WavePredictionRequest>(DEFAULT_INPUT)

  const mutation = useMutation({
    mutationFn: (payload: WavePredictionRequest) =>
      apiClient.post<WavePredictionResponse>('/api/v1/predict/wave', payload),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Wave AI</h1>
        <p className="text-sm text-mist-500">
          Test the Wave Intelligence Engine's anomaly inference
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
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
            onClick={() => mutation.mutate(input)}
            disabled={mutation.isPending}
            className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {mutation.isPending ? 'Running inference…' : 'Run Inference'}
          </button>
        </Card>

        <Card>
          <p className="mb-4 text-sm font-medium text-white">Result</p>
          {mutation.isPending && <Loading label="Running model" />}
          {mutation.isError && (
            <p className="text-sm text-critical-400">
              Prediction failed — model may not be trained yet. Run `python -m ml.wave.train`.
            </p>
          )}
          {mutation.data && (
            <div className="flex flex-col gap-4">
              <div className="flex items-center gap-2">
                <StatusBadge
                  passed={!mutation.data.isAnomaly}
                  label={mutation.data.isAnomaly ? 'ANOMALY' : 'NOMINAL'}
                />
                {mutation.data.isPreliminary && <StatusBadge passed={false} label="preliminary" />}
              </div>
              <ConfidenceBar value={mutation.data.confidence} label="Confidence" />
              <div className="grid grid-cols-2 gap-3 text-xs text-mist-400">
                <span>Anomaly score: {mutation.data.anomalyScore.toFixed(4)}</span>
                <span>Latency: {mutation.data.processingTimeMs.toFixed(1)}ms</span>
                <span className="col-span-2">Model version: {mutation.data.modelVersion}</span>
              </div>
              {mutation.data.preliminaryNote && (
                <p className="rounded-md border border-warning-500/30 bg-warning-500/5 p-2 text-xs text-warning-400">
                  {mutation.data.preliminaryNote}
                </p>
              )}
              <div>
                <p className="mb-2 text-xs font-medium uppercase tracking-wide text-mist-500">
                  Top Contributing Features (SHAP)
                </p>
                <ul className="flex flex-col gap-1">
                  {mutation.data.topContributingFeatures.map((f) => (
                    <li key={f.feature} className="flex justify-between text-xs text-mist-400">
                      <span>{f.feature}</span>
                      <span
                        className={f.contribution < 0 ? 'text-critical-400' : 'text-signal-400'}
                      >
                        {f.contribution.toFixed(4)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
          {!mutation.data && !mutation.isPending && !mutation.isError && (
            <p className="text-sm text-mist-500">Submit values to run inference.</p>
          )}
        </Card>
      </div>
    </div>
  )
}
