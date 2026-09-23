
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { NumberField } from '@/components/ui/NumberField'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Loading } from '@/components/ui/Loading'
import { apiClient } from '@/lib/apiClient'
import type {
  GeomagneticPredictionRequest,
  GeomagneticPredictionResponse,
} from '@/types/ai'

const DEFAULT_INPUT: GeomagneticPredictionRequest = {
  magnetic_intensity_nt: 51477.1908,
  magnetic_x_nt: 20462.3,
  magnetic_y_nt: 2928.9,
  magnetic_z_nt: 47128.0,
  magnetic_change_nt: 0.0448,
  magnetic_rate_nt_per_min: 0.0448,
  intensity_rolling_mean_nt: 51475.8638,
  intensity_rolling_std_nt: 0.7934,
  intensity_deviation_from_rolling_mean_nt: 1.3270,
}

const FIELD_LABELS: Record<keyof GeomagneticPredictionRequest, string> = {
  magnetic_intensity_nt: 'Magnetic Intensity (nT)',
  magnetic_x_nt: 'Magnetic X (nT)',
  magnetic_y_nt: 'Magnetic Y (nT)',
  magnetic_z_nt: 'Magnetic Z (nT)',
  magnetic_change_nt: 'Magnetic Change (nT)',
  magnetic_rate_nt_per_min: 'Magnetic Rate (nT/min)',
  intensity_rolling_mean_nt: 'Rolling Mean Intensity (nT)',
  intensity_rolling_std_nt: 'Rolling Std. Intensity (nT)',
  intensity_deviation_from_rolling_mean_nt: 'Intensity Deviation (nT)',
}

const TIER_LABEL: Record<GeomagneticPredictionResponse['riskTier'], string> = {
  normal: 'NORMAL',
  warning: 'WARNING',
  critical: 'CRITICAL',
}

export function GeomagneticAIPage() {
  const [input, setInput] =
    useState<GeomagneticPredictionRequest>(DEFAULT_INPUT)

  const mutation = useMutation({
    mutationFn: (payload: GeomagneticPredictionRequest) =>
      apiClient.post<GeomagneticPredictionResponse>(
        '/api/v1/predict/magnetic',
        payload,
      ),
  })

  const liveMutation = useMutation({
    mutationFn: () =>
      apiClient.post<GeomagneticPredictionResponse>(
        '/api/v1/predict/magnetic/live',
         {},
      ),
  })

  const result = liveMutation.data ?? mutation.data
  const isPending = mutation.isPending || liveMutation.isPending
  const isError = mutation.isError || liveMutation.isError

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Geomagnetic AI</h1>
        <p className="text-sm text-mist-500">
          Run the trained nine-feature geomagnetic model using either manual
          features or the latest real BOU observations stored in PostgreSQL.
        </p>
      </div>

      <Card>
        <div className="flex flex-col gap-3">
          <div>
            <p className="text-sm font-medium text-white">
              Live BOU Operational Prediction
            </p>
            <p className="mt-1 text-xs text-mist-500">
              Automatically uses the latest 60 continuous one-minute
              INTERMAGNET/BGS BOU observations from PostgreSQL.
            </p>
          </div>

          <button
            type="button"
            onClick={() => liveMutation.mutate()}
            disabled={isPending}
            className="w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {liveMutation.isPending
              ? 'Running Live BOU Prediction...'
              : 'Run Live BOU Prediction'}
          </button>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <p className="mb-4 text-sm font-medium text-white">
            Manual Geomagnetic Features
          </p>

          <div className="grid grid-cols-2 gap-3">
            {(
              Object.keys(DEFAULT_INPUT) as (
                keyof GeomagneticPredictionRequest
              )[]
            ).map((key) => (
              <NumberField
                key={key}
                label={FIELD_LABELS[key]}
                value={input[key]}
                onChange={(value) =>
                  setInput((previous) => ({
                    ...previous,
                    [key]: value,
                  }))
                }
              />
            ))}
          </div>

          <button
            type="button"
            onClick={() => mutation.mutate(input)}
            disabled={isPending}
            className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {mutation.isPending ? 'Running Inference...' : 'Run Manual Inference'}
          </button>
        </Card>

        <Card>
          <p className="mb-4 text-sm font-medium text-white">Result</p>

          {isPending && <Loading label="Running model" />}

          {isError && (
            <p className="text-sm text-critical-400">
              Prediction failed. Check that the backend API is running and
              that the registered geomagnetic model is available.
            </p>
          )}

          {result && !isPending && (
            <div className="flex flex-col gap-4">
              <div className="flex items-center gap-2">
                <StatusBadge
                  passed={result.riskTier === 'normal'}
                  label={TIER_LABEL[result.riskTier]}
                />

                {result.isPreliminary && (
                  <StatusBadge passed={false} label="PRELIMINARY" />
                )}
              </div>

              <ConfidenceBar
                value={result.confidence}
                label="Confidence"
              />

              <div className="grid grid-cols-2 gap-3 text-xs text-mist-400">
                <span>
                  Anomaly score: {result.anomalyScore.toFixed(4)}
                </span>

                <span>
                  Latency: {result.processingTimeMs.toFixed(1)} ms
                </span>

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

                <ul className="flex flex-col gap-2">
                  {result.topContributingFeatures.map((feature) => (
                    <li
                      key={feature.feature}
                      className="rounded-md border border-white/5 bg-white/[0.02] p-2"
                    >
                      <div className="flex justify-between gap-3 text-xs">
                        <span className="text-mist-300">
                          {feature.feature}
                        </span>

                        <span
                          className={
                            feature.contribution < 0
                              ? 'text-critical-400'
                              : 'text-signal-400'
                          }
                        >
                          {feature.contribution.toFixed(4)}
                        </span>
                      </div>

                      <div className="mt-1 text-[11px] text-mist-500">
                        Value: {feature.value.toFixed(4)}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {!result &&
            !isPending &&
            !isError && (
              <p className="text-sm text-mist-500">
                Run a live BOU prediction or submit manual geomagnetic
                features to run inference.
              </p>
            )}
        </Card>
      </div>
    </div>
  )
}