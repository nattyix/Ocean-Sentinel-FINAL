import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { NumberField } from '@/components/ui/NumberField'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Loading } from '@/components/ui/Loading'
import { apiClient } from '@/lib/apiClient'
import type {
  CommunicationPredictionRequest,
  CommunicationPredictionResponse,
} from '@/types/ai'

const DEFAULT_INPUT: CommunicationPredictionRequest = {
  latency_ms: 450.0,
  packet_loss_pct: 0.5,
  signal_strength_dbm: -85.0,
  dropout_duration_s: 0.0,
  reliability_score: 0.9,
  rolling_dropout_rate: 0.0,
}

const FIELD_LABELS: Record<keyof CommunicationPredictionRequest, string> = {
  latency_ms: 'Latency (ms)',
  packet_loss_pct: 'Packet Loss (%)',
  signal_strength_dbm: 'Signal Strength (dBm)',
  dropout_duration_s: 'Dropout Duration (s)',
  reliability_score: 'Reliability Score',
  rolling_dropout_rate: 'Rolling Dropout Rate',
}

function PredictionResult({
  data,
}: {
  data: CommunicationPredictionResponse
}) {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2">
        <StatusBadge
          passed={!data.isAnomaly}
          label={data.isAnomaly ? 'FAILURE RISK' : 'HEALTHY'}
        />

        {data.isPreliminary && (
          <StatusBadge passed={false} label="PRELIMINARY" />
        )}
      </div>

      <ConfidenceBar
        value={data.healthScore}
        label="Health Score"
      />

      <ConfidenceBar
        value={data.failureProbability}
        label="Failure Probability"
      />

      <div className="grid grid-cols-2 gap-3 text-xs text-mist-400">
        <span>
          Confidence: {(data.confidence * 100).toFixed(1)}%
        </span>

        <span>
          Latency: {data.processingTimeMs.toFixed(1)}ms
        </span>

        <span className="col-span-2">
          Model version: {data.modelVersion}
        </span>
      </div>

      <div>
        <p className="mb-2 text-xs font-medium uppercase tracking-wide text-mist-500">
          Top Contributing Features
        </p>

        <ul className="flex flex-col gap-1">
          {data.topContributingFeatures.map((feature) => (
            <li
              key={feature.feature}
              className="flex justify-between text-xs text-mist-400"
            >
              <span>{feature.feature}</span>

              <span
                className={
                  feature.contribution < 0
                    ? 'text-critical-400'
                    : 'text-signal-400'
                }
              >
                {feature.contribution.toFixed(4)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

/** Communication AI testing and live inference page. */
export function CommunicationAIPage() {
  const [input, setInput] =
    useState<CommunicationPredictionRequest>(DEFAULT_INPUT)

  const [stationId, setStationId] = useState(2)

  const manualMutation = useMutation({
    mutationFn: (payload: CommunicationPredictionRequest) =>
      apiClient.post<CommunicationPredictionResponse>(
        '/api/v1/predict/network',
        payload,
      ),
  })

  const liveMutation = useMutation({
    mutationFn: (id: number) =>
      apiClient.post<CommunicationPredictionResponse>(
        `/api/v1/predict/network/live?station_id=${id}`,
        {},
      ),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">
          Communication AI
        </h1>

        <p className="text-sm text-mist-500">
          Communication link health and anomaly intelligence
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <p className="mb-4 text-sm font-medium text-white">
            Live Communication Inference
          </p>

          <p className="mb-4 text-xs text-mist-500">
            Runs the registered communication model against the latest
            stored communication events for the selected station.
          </p>

          <NumberField
            label="Station ID"
            value={stationId}
            onChange={setStationId}
          />

          <button
            type="button"
            onClick={() => liveMutation.mutate(stationId)}
            disabled={liveMutation.isPending}
            className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {liveMutation.isPending
              ? 'Running Live Inference…'
              : 'Run Live Inference'}
          </button>

          {liveMutation.isError && (
            <p className="mt-3 text-sm text-critical-400">
              Live prediction failed. Check that the backend is running
              and that the station has enough communication history.
            </p>
          )}
        </Card>

        <Card>
          <p className="mb-4 text-sm font-medium text-white">
            Live Result
          </p>

          {liveMutation.isPending && (
            <Loading label="Running live model" />
          )}

          {liveMutation.data && (
            <PredictionResult data={liveMutation.data} />
          )}

          {!liveMutation.data &&
            !liveMutation.isPending &&
            !liveMutation.isError && (
              <p className="text-sm text-mist-500">
                Run live inference to evaluate the latest stored
                communication state.
              </p>
            )}
        </Card>
      </div>

      <div>
        <h2 className="mb-4 text-sm font-medium text-white">
          Manual Model Testing
        </h2>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <p className="mb-4 text-sm font-medium text-white">
              Sensor Values
            </p>

            <div className="grid grid-cols-2 gap-3">
              {(
                Object.keys(DEFAULT_INPUT) as (
                  keyof CommunicationPredictionRequest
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
              onClick={() => manualMutation.mutate(input)}
              disabled={manualMutation.isPending}
              className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
            >
              {manualMutation.isPending
                ? 'Running Inference…'
                : 'Run Manual Inference'}
            </button>
          </Card>

          <Card>
            <p className="mb-4 text-sm font-medium text-white">
              Manual Result
            </p>

            {manualMutation.isPending && (
              <Loading label="Running model" />
            )}

            {manualMutation.isError && (
              <p className="text-sm text-critical-400">
                Prediction failed. Check that the backend API is
                running and that the registered communication model
                is available.
              </p>
            )}

            {manualMutation.data && (
              <PredictionResult data={manualMutation.data} />
            )}

            {!manualMutation.data &&
              !manualMutation.isPending &&
              !manualMutation.isError && (
                <p className="text-sm text-mist-500">
                  Submit values to run manual inference.
                </p>
              )}
          </Card>
        </div>
      </div>
    </div>
  )
}