/**
 * Model Insights — AI performance and live-inference dashboard.
 *
 * Every value on this page is read from an existing backend endpoint:
 *   /api/v1/fusion/latest, /fusion/history   persisted fusion inference records
 *   /api/v1/model-insights                   persisted training/eval reports
 *   /api/v1/hardware/status, /telemetry       persisted ESP32 telemetry
 *   /api/v1/sentinel-log (AI_DETECTION)      persisted per-module inference
 *
 * Nothing is synthesised in the browser. When an endpoint has no record the
 * panel renders an explicit unavailable state, so the page stays honest both
 * before and after the physical hardware is connected.
 */

import { useDeferredValue, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { apiClient } from '@/lib/apiClient'
import type { TelemetryOut, Vector3 } from '@/types/hardware'
import type { EngineInsight, ModelInsights } from '@/types/ai'
import type { FusionResult, MaritimeRisk, ModuleName } from '@/types/fusion'
import type { SentinelLogEvent, SentinelProvenance } from '@/types/sentinelLog'

/* ------------------------------------------------------------------ *
 * Constants
 * ------------------------------------------------------------------ */

/* Labels mirror the /model-insights contract keys exactly. There is no
   "fusion" training report: fusion is a runtime orchestrator over the trained
   wave/geomagnetic/communication engines, so its live state is surfaced by the
   overall status and latest-inference panels rather than by relabelling CV. */
const MODEL_KEYS: { key: keyof ModelInsights; label: string; short: string }[] = [
  { key: 'wave', label: 'Wave AI', short: 'Wave' },
  { key: 'geomagnetic', label: 'Geomagnetic AI', short: 'Geomagnetic' },
  { key: 'communication', label: 'Communication AI', short: 'Communication' },
  { key: 'cv', label: 'Computer Vision', short: 'CV' },
]

const MODULE_LABELS: Record<ModuleName, string> = {
  wave: 'Wave',
  geomagnetic: 'Geomagnetic',
  communication: 'Communication',
  cv: 'CV',
}

const TIME_RANGES = [
  { value: '1', label: 'Last 1 hour', hours: 1 },
  { value: '24', label: 'Last 24 hours', hours: 24 },
  { value: '168', label: 'Last 7 days', hours: 168 },
  { value: 'all', label: 'All available', hours: null },
] as const

const RISK_TONE: Record<MaritimeRisk, string> = {
  SAFE: '#34d399',
  LOW: '#38bdf8',
  MODERATE: '#fbbf24',
  HIGH: '#fb923c',
  CRITICAL: '#f87171',
}

const HIGH_RISK_TIERS: MaritimeRisk[] = ['HIGH', 'CRITICAL']
const ANOMALY_TIERS: MaritimeRisk[] = ['MODERATE', 'HIGH', 'CRITICAL']

/* A fusion record older than this is reported as stale rather than as the
   current risk picture. /fusion/predict is pull-based, so the newest record
   can legitimately lag live telemetry. */
const STALE_INFERENCE_SECONDS = 120

/* Mirrors backend/app/services/fusion/risk_aggregator.py::risk_score_to_tier.
   AI_DETECTION events persist a numeric riskScore, not a tier string, so the
   tier has to be recomputed from the same thresholds the service uses. */
function riskTierFromScore(riskScore: number): MaritimeRisk {
  if (riskScore < 0.2) return 'SAFE'
  if (riskScore < 0.4) return 'LOW'
  if (riskScore < 0.6) return 'MODERATE'
  if (riskScore < 0.8) return 'HIGH'
  return 'CRITICAL'
}

function detectionRiskTier(event: SentinelLogEvent): MaritimeRisk {
  const score = Number(event.metadata.riskScore)
  return Number.isFinite(score) ? riskTierFromScore(score) : 'SAFE'
}

const PROVENANCE_TONE = {
  REAL: 'real',
  DERIVED: 'derived',
  SIMULATED: 'simulated',
} as const satisfies Record<SentinelProvenance, 'real' | 'derived' | 'simulated'>

const PROVENANCE_MEANING: Record<SentinelProvenance, string> = {
  REAL: 'REAL — persisted inference record',
  DERIVED: 'DERIVED — calculated from persisted records',
  SIMULATED: 'SIMULATED — produced by a test control, not the model pipeline',
}

const UNAVAILABLE = 'Unavailable'

/* ------------------------------------------------------------------ *
 * Small shared primitives
 * ------------------------------------------------------------------ */

function SectionTitle({ children, hint }: { children: string; hint?: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="text-xs font-semibold text-white">{children}</h2>
      {hint && <span className="text-[8px] uppercase tracking-widest text-mist-600">{hint}</span>}
    </div>
  )
}

function Kpi({
  label,
  value,
  tone = '#5eead4',
  glyph,
  note,
  provenance,
}: {
  label: string
  value: string | number
  tone?: string
  glyph: string
  note?: string
  provenance?: 'real' | 'derived' | 'unavailable'
}) {
  const provenanceLabel =
    provenance === 'real'
      ? 'REAL'
      : provenance === 'derived'
        ? 'DERIVED'
        : provenance === 'unavailable'
          ? 'UNAVAILABLE'
          : null
  const provenanceTone =
    provenance === 'real' ? '#34d399' : provenance === 'derived' ? '#38bdf8' : '#64748b'
  return (
    <div className="flex min-w-0 items-center gap-3 rounded-lg border border-abyss-600 bg-abyss-900/75 px-3 py-2.5">
      <span
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold"
        style={{ backgroundColor: `${tone}18`, color: tone }}
      >
        {glyph}
      </span>
      <div className="min-w-0">
        <p className="truncate font-mono text-base font-semibold text-white">{value}</p>
        <p className="truncate text-[9px] text-mist-400">
          {label}
          {provenanceLabel ? (
            <span className="ml-1 font-mono text-[7px]" style={{ color: provenanceTone }}>
              {provenanceLabel}
            </span>
          ) : null}
        </p>
        {note && <p className="truncate text-[8px] text-mist-600">{note}</p>}
      </div>
    </div>
  )
}

/* Renders an elapsed age from real timestamps only. */
function formatAge(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return UNAVAILABLE
  if (seconds < 60) return `${seconds.toFixed(0)}s`
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}m`
  if (seconds < 86_400) return `${(seconds / 3600).toFixed(1)}h`
  return `${(seconds / 86_400).toFixed(1)}d`
}

function Unavailable({ reason }: { reason?: string | null }) {
  return (
    <p className="text-[10px] text-mist-500">
      {UNAVAILABLE}
      {reason ? ` — ${reason}` : ''}
    </p>
  )
}

function EmptyState({ message, hint }: { message: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-abyss-600 px-4 py-8 text-center">
      <p className="text-[11px] text-mist-300">{message}</p>
      {hint && <p className="mt-1 max-w-sm text-[9px] text-mist-600">{hint}</p>}
    </div>
  )
}

function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-critical-500/30 bg-critical-500/5 px-4 py-6 text-center">
      <p className="text-[11px] text-critical-300">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded border border-abyss-600 px-2.5 py-1 text-[9px] text-mist-300 hover:border-signal-400/50 hover:text-signal-400"
        >
          Retry
        </button>
      )}
    </div>
  )
}

/* ------------------------------------------------------------------ *
 * Sparkline — draws only values supplied by the API
 * ------------------------------------------------------------------ */

function AxisSparkline({
  values,
  color,
  height = 34,
}: {
  values: number[]
  color: string
  height?: number
}) {
  if (values.length < 2) {
    return (
      <div
        className="flex items-center justify-center rounded border border-abyss-700 text-[8px] text-mist-600"
        style={{ height }}
      >
        Not enough packets
      </div>
    )
  }
  const width = 240
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1
  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width
      const y = height - ((v - min) / range) * (height - 4) - 2
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className="w-full rounded border border-abyss-700 bg-abyss-950/50"
      style={{ height }}
      role="img"
      aria-label="Real telemetry history"
    >
      <polyline points={points} fill="none" stroke={color} strokeWidth="1.5" />
    </svg>
  )
}

function SensorInput({
  title,
  unit,
  value,
  history,
  color,
  source,
}: {
  title: string
  unit: string
  value: Vector3 | undefined
  history: number[]
  color: string
  source?: string
}) {
  return (
    <div className="rounded-lg border border-abyss-700 bg-abyss-900/50 p-2.5">
      <div className="flex items-center justify-between">
        <p className="text-[10px] font-semibold text-white">{title}</p>
        <span className="text-[8px] text-mist-600">{source ? `${source} · ${unit}` : unit}</span>
      </div>
      <div className="mt-1.5 grid grid-cols-3 gap-1">
        {(['x', 'y', 'z'] as const).map((axis) => (
          <div key={axis} className="text-center">
            <p className="text-[8px] uppercase text-mist-600">{axis}</p>
            <p className="font-mono text-[11px] font-semibold" style={{ color }}>
              {value ? value[axis].toFixed(2) : '—'}
            </p>
          </div>
        ))}
      </div>
      <div className="mt-2">
        <AxisSparkline values={history} color={color} />
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ *
 * Page
 * ------------------------------------------------------------------ */

export function AIPerformanceDashboardPage() {
  const [timeRange, setTimeRange] = useState('24')
  const [device, setDevice] = useState('')
  const [model, setModel] = useState('')
  const [result, setResult] = useState('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const deferredSearch = useDeferredValue(search)

  const { statusQuery, telemetryQuery } = useHardwareInspection()

  /* ---------------- data sources (all pre-existing endpoints) --------- */

  const latestQuery = useQuery({
    queryKey: ['model-insights', 'fusion', 'latest'],
    queryFn: () => apiClient.get<FusionResult>('/api/v1/fusion/latest'),
    refetchInterval: 15_000,
    retry: false,
  })

  const historyQuery = useQuery({
    queryKey: ['model-insights', 'fusion', 'history'],
    queryFn: () => apiClient.get<FusionResult[]>('/api/v1/fusion/history', { limit: 300 }),
    refetchInterval: 15_000,
    retry: false,
  })

  const insightsQuery = useQuery({
    queryKey: ['model-insights', 'engines'],
    queryFn: () => apiClient.get<ModelInsights>('/api/v1/model-insights'),
    refetchInterval: 60_000,
    retry: false,
  })

  const rangeHours = TIME_RANGES.find((r) => r.value === timeRange)?.hours
  const rangeCutoff = rangeHours == null ? null : new Date().getTime() - rangeHours * 3_600_000

  const detectionQuery = useQuery({
    queryKey: ['model-insights', 'detections', timeRange, device],
    queryFn: () =>
      apiClient.get<{
        items: SentinelLogEvent[]
        summary: { events: number; aiDetections: number }
        hasMore: boolean
      }>('/api/v1/sentinel-log', {
        limit: 300,
        event_type: 'AI_DETECTION',
        device_id: device || undefined,
        // Computed inside queryFn so the window is relative to the request time.
        start:
          rangeHours == null
            ? undefined
            : new Date(Date.now() - rangeHours * 3_600_000).toISOString(),
        include_telemetry: false,
      }),
    refetchInterval: 15_000,
    retry: false,
  })

  /* ---------------- derived values --------------------------------- */

  const status = statusQuery.data
  const telemetry = useMemo(() => telemetryQuery.data ?? [], [telemetryQuery.data])
  const latestPacket = status?.lastTelemetry ?? telemetry[0]
  const statusAvailable = status != null && !statusQuery.isError
  const deviceOnline = statusAvailable && status.online
  /* Device ID is only ever shown when an endpoint actually reports it, so the
     constant is never used as a stand-in for real data. */
  const deviceId = status?.deviceId ?? latestPacket?.deviceId ?? null
  const chronological = useMemo(() => [...telemetry].reverse(), [telemetry])
  /* /api/v1/fusion/history accepts only `limit`, so the selected window is
     applied here on the returned records instead of as a server-side filter. */
  const history = useMemo(() => {
    const all = historyQuery.data ?? []
    if (rangeCutoff == null) return all
    return all.filter((row) => new Date(row.predictionTimestamp).getTime() >= rangeCutoff)
  }, [historyQuery.data, rangeCutoff])
  const detections = useMemo(() => detectionQuery.data?.items ?? [], [detectionQuery.data])
  const engines = insightsQuery.data

  /* Newest persisted inference per engine, taken from the engine's own
     AI_DETECTION record rather than the fusion-level timestamp, so a module
     that stopped inferring is not shown as if it had just run. */
  const lastInferenceByModule = useMemo(() => {
    const newest = new Map<string, SentinelLogEvent>()
    for (const event of detections) {
      const name = String(event.metadata.module ?? '')
      if (!name || newest.has(name)) continue
      const held = newest.get(name)
      if (!held || new Date(event.timestamp).getTime() > new Date(held.timestamp).getTime()) {
        newest.set(name, event)
      }
    }
    return newest
  }, [detections])

  const telemetryRate = useMemo(() => {
    const intervals: number[] = []
    const newest = telemetry.slice(0, 11)
    for (let i = 0; i < newest.length - 1; i += 1) {
      const current = newest[i]
      const older = newest[i + 1]
      if (!current || !older) continue
      const seconds =
        (new Date(current.receivedAt).getTime() - new Date(older.receivedAt).getTime()) / 1000
      if (seconds > 0) intervals.push(seconds)
    }
    if (!intervals.length) return null
    return intervals.length / intervals.reduce((sum, v) => sum + v, 0)
  }, [telemetry])

  /* Inference rows come from persisted AI_DETECTION events, the real record
     of every per-module inference the pipeline has produced. */
  const rows = useMemo(() => {
    const needle = deferredSearch.trim().toLowerCase()
    return detections
      .filter((event) => {
        const name = String(event.metadata.module ?? '')
        if (model && name !== model) return false
        if (result && event.title.toLowerCase().includes(result) === false) return false
        if (device && event.deviceId !== device) return false
        if (!needle) return true
        return [event.title, event.description, event.source, event.deviceId ?? '']
          .join(' ')
          .toLowerCase()
          .includes(needle)
      })
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
  }, [detections, deferredSearch, device, model, result])

  const selected = useMemo(
    () => rows.find((row) => row.id === selectedId) ?? rows[0] ?? null,
    [rows, selectedId],
  )

  /* KPI values — derived only from real records */
  /* Server summary covers the whole selected range; the loaded page is capped
     at 300 rows, so the ratio KPIs are computed from the page and the totals
     KPI from the server count to avoid implying a full scan. */
  const detectionSummary = detectionQuery.data?.summary
  const detectionsTruncated = detectionQuery.data?.hasMore ?? false
  const inferenceCount = detectionSummary?.aiDetections ?? detections.length
  const loadedCount = detections.length
  const anomalyCount = detections.filter((event) =>
    ANOMALY_TIERS.includes(detectionRiskTier(event)),
  ).length
  const highRiskCount = detections.filter((event) =>
    HIGH_RISK_TIERS.includes(detectionRiskTier(event)),
  ).length
  const latencies = history.filter((row) => Number.isFinite(row.fusionLatencyMs))
  const meanLatency = latencies.length
    ? latencies.reduce((sum, row) => sum + row.fusionLatencyMs, 0) / latencies.length
    : null

  /* Telemetry can be live while the newest fusion record is hours old, because
     /fusion/predict is pull-based. The age is shown explicitly so a persisted
     inference is never read as live inference. */
  const latestInferenceAgeSeconds = latestQuery.data
    ? (new Date().getTime() - new Date(latestQuery.data.predictionTimestamp).getTime()) / 1000
    : null
  const inferenceStale =
    latestInferenceAgeSeconds != null && latestInferenceAgeSeconds > STALE_INFERENCE_SECONDS

  const overallStatus = (() => {
    if (latestQuery.isError || insightsQuery.isError)
      return { label: 'UNAVAILABLE', tone: '#64748b' }
    const trained = engines ? MODEL_KEYS.filter((m) => engines[m.key].trained).length : 0
    if (trained === 0) return { label: 'NO MODELS', tone: '#64748b' }
    if (!deviceOnline) return { label: 'NO HARDWARE', tone: '#fbbf24' }
    if (inferenceStale) return { label: 'INFERENCE STALE', tone: '#fbbf24' }
    return { label: 'OPERATIONAL', tone: '#34d399' }
  })()

  const riskSeries = history
    .map((row) => row.riskScore)
    .filter((v) => Number.isFinite(v))
    .reverse()
  const confidenceSeries = history
    .map((row) => row.overallConfidence)
    .filter((v) => Number.isFinite(v))
    .reverse()

  const timeRangeLabel = TIME_RANGES.find((r) => r.value === timeRange)?.label ?? ''
  const controlClass =
    'min-w-0 rounded-md border border-abyss-600 bg-abyss-950/70 px-3 py-2 text-[10px] text-mist-200 outline-none focus:border-signal-400/60'
  const availableModules = Array.from(
    new Set(detections.map((event) => String(event.metadata.module ?? 'unknown'))),
  )
  const availableResults = Array.from(new Set(detections.map((event) => event.title)))
  const availableDevices =
    (detectionQuery.data as { devices?: string[] } | undefined)?.devices ?? []

  const retryAll = () => {
    latestQuery.refetch()
    historyQuery.refetch()
    insightsQuery.refetch()
    detectionQuery.refetch()
  }

  return (
    <div className="flex flex-col gap-3">
      {/* ------------------------------------------------ header */}
      <section className="grid items-center gap-3 xl:grid-cols-[minmax(250px,.9fr)_minmax(0,2.4fr)]">
        <div className="flex items-center gap-3">
          <span className="font-mono text-4xl text-sky-400">◈</span>
          <div>
            <h1 className="text-2xl font-semibold text-white">Model Insights</h1>
            <p className="text-xs text-mist-400">
              Live AI model performance and real-time inference results
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
          <Kpi
            label="Inferences"
            value={detectionQuery.isError ? UNAVAILABLE : inferenceCount}
            tone="#38bdf8"
            glyph="▤"
            note={detectionQuery.isError ? '' : `${timeRangeLabel} · server total`}
            provenance="real"
          />
          <Kpi
            label="Anomalies Detected"
            value={detectionQuery.isError ? UNAVAILABLE : anomalyCount}
            tone="#a78bfa"
            glyph="!"
            note={
              detectionsTruncated
                ? `risk score ≥ 0.60 · first ${loadedCount} of range`
                : 'risk score ≥ 0.60'
            }
            provenance="derived"
          />
          <Kpi
            label="High Risk Events"
            value={detectionQuery.isError ? UNAVAILABLE : highRiskCount}
            tone="#fb7185"
            glyph="▲"
            note={
              detectionsTruncated
                ? `risk score ≥ 0.80 · first ${loadedCount} of range`
                : 'risk score ≥ 0.80'
            }
            provenance="derived"
          />
          <Kpi
            label="Model Accuracy"
            value={UNAVAILABLE}
            tone="#64748b"
            glyph="◎"
            note="not reported by /model-insights"
            provenance="unavailable"
          />
          <Kpi
            label="Avg Inference Time"
            value={meanLatency == null ? UNAVAILABLE : `${meanLatency.toFixed(1)} ms`}
            tone="#fb923c"
            glyph="⏱"
            note={`${latencies.length} fusion records`}
            provenance="derived"
          />
          <Kpi
            label="Overall Model Status"
            value={overallStatus.label}
            tone={overallStatus.tone}
            glyph="◉"
            note={`${engines ? MODEL_KEYS.filter((m) => engines[m.key].trained).length : 0}/4 trained`}
            provenance="derived"
          />
        </div>
      </section>

      <div className="grid items-stretch gap-3 xl:grid-cols-2">
        {/* ---------------------------------------- live telemetry input */}
        <Card className="p-3.5">
          <SectionTitle hint="persisted ESP32 records">⚙ Live Telemetry Input</SectionTitle>

          <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded-md border border-abyss-700 bg-abyss-950/50 px-2.5 py-1.5 text-[9px]">
            <span
              className={`h-2 w-2 rounded-full ${deviceOnline ? 'bg-signal-400' : 'bg-mist-600'}`}
            />
            <span className={deviceOnline ? 'text-signal-400' : 'text-mist-500'}>
              {statusAvailable ? (deviceOnline ? 'LIVE' : 'OFFLINE') : 'UNAVAILABLE'}
            </span>
            <span className="text-mist-600">·</span>
            <span className="text-mist-400">Device {deviceId ?? UNAVAILABLE}</span>
            <span className="text-mist-600">·</span>
            <span className="text-mist-400">
              Sequence {latestPacket ? latestPacket.sequence : UNAVAILABLE}
            </span>
            <span className="text-mist-600">·</span>
            <span className="text-mist-400">
              Packet age{' '}
              {status?.secondsSinceLastSeen == null
                ? UNAVAILABLE
                : `${status.secondsSinceLastSeen.toFixed(1)}s`}
            </span>
            <span className="text-mist-600">·</span>
            <span className="text-mist-400">
              Rate {telemetryRate == null ? UNAVAILABLE : `${telemetryRate.toFixed(2)} Hz`}
            </span>
            <span className="text-mist-600">·</span>
            <span className="text-mist-400">
              Uptime{' '}
              {latestPacket
                ? `${Math.floor(latestPacket.uptimeS / 3600)}h ${Math.floor(
                    (latestPacket.uptimeS % 3600) / 60,
                  )}m`
                : UNAVAILABLE}
            </span>
            <span className="ml-auto">
              {!statusAvailable ? (
                <SourceBadge tone="unavailable">Hardware data unavailable</SourceBadge>
              ) : deviceOnline ? (
                <SourceBadge tone="real">Real hardware data</SourceBadge>
              ) : (
                <SourceBadge tone="derived">Last known hardware data (offline)</SourceBadge>
              )}
            </span>
          </div>

          {/* Sensor identity and health are read from the persisted packet's own
              sensorStatus field, not assumed from the component layout. */}
          {latestPacket ? (
            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[8px] text-mist-500">
              <span>
                MPU6050{' '}
                <span
                  className={
                    latestPacket.sensorStatus.mpu6050 === 'ok'
                      ? 'text-mist-300'
                      : 'text-warning-400'
                  }
                >
                  {latestPacket.sensorStatus.mpu6050}
                </span>
              </span>
              <span>
                {latestPacket.sensorStatus.magnetometer_model || 'Magnetometer'}{' '}
                <span
                  className={
                    latestPacket.sensorStatus.magnetometer === 'ok'
                      ? 'text-mist-300'
                      : 'text-warning-400'
                  }
                >
                  {latestPacket.sensorStatus.magnetometer}
                </span>
              </span>
              <span>
                Firmware{' '}
                <span className="font-mono text-mist-300">
                  {latestPacket.firmwareVersion || UNAVAILABLE}
                </span>
              </span>
              {latestPacket.wifiRssiDbm == null ? null : (
                <span>
                  Wi-Fi RSSI{' '}
                  <span className="font-mono text-mist-300">{latestPacket.wifiRssiDbm} dBm</span>
                </span>
              )}
            </div>
          ) : null}

          {telemetryQuery.isError ? (
            <div className="mt-3">
              <ErrorState
                message="Telemetry endpoint unavailable."
                onRetry={() => telemetryQuery.refetch()}
              />
            </div>
          ) : telemetry.length === 0 ? (
            <div className="mt-3">
              <EmptyState
                message="No telemetry packets recorded yet."
                hint="Sensor panels populate automatically once the ESP32 posts packets to the backend."
              />
            </div>
          ) : (
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <SensorInput
                title="Accelerometer"
                unit="m/s²"
                value={latestPacket?.accelerometer}
                history={chronological.map((r: TelemetryOut) => r.accelerometer.x)}
                color="#34d399"
              />
              <SensorInput
                title="Gyroscope"
                unit="°/s"
                value={latestPacket?.gyroscope}
                history={chronological.map((r: TelemetryOut) => r.gyroscope.x)}
                color="#fb923c"
              />
              <SensorInput
                title="Magnetic Field"
                unit="µT (x)"
                value={latestPacket?.magneticField}
                history={chronological.map((r: TelemetryOut) => r.magneticField.x)}
                color="#a78bfa"
                source={latestPacket?.sensorStatus.magnetometer_model || undefined}
              />
            </div>
          )}
        </Card>

        {/* ---------------------------------------- model status */}
        <Card className="p-3.5">
          <SectionTitle hint="persisted training reports">◉ Model Status</SectionTitle>

          {insightsQuery.isError ? (
            <div className="mt-3">
              <ErrorState
                message="Model insights endpoint unavailable."
                onRetry={() => insightsQuery.refetch()}
              />
            </div>
          ) : insightsQuery.isPending ? (
            <p className="mt-6 text-center text-[10px] text-mist-500">Loading model reports…</p>
          ) : (
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {MODEL_KEYS.map(({ key, label, short }) => {
                const moduleEvent = lastInferenceByModule.get(short.toLowerCase()) ?? null
                const moduleDetail = latestQuery.data?.moduleDetails.find(
                  (d) => d.module === short.toLowerCase(),
                )
                const confidence =
                  moduleEvent?.metadata.confidence != null
                    ? Number(moduleEvent.metadata.confidence)
                    : (moduleDetail?.confidence ?? null)
                return (
                  <EngineStatusCard
                    key={key}
                    label={label}
                    insight={engines?.[key]}
                    lastInferenceAt={moduleEvent?.timestamp ?? null}
                    lastConfidence={Number.isFinite(confidence) ? confidence : null}
                    lastSummary={
                      typeof moduleEvent?.metadata.raw_summary === 'string'
                        ? moduleEvent.metadata.raw_summary
                        : (moduleDetail?.raw_summary ?? 'No inference recorded for this engine.')
                    }
                  />
                )
              })}
            </div>
          )}
        </Card>
      </div>

      <div className="grid items-stretch gap-3 xl:grid-cols-2">
        {/* ---------------------------------------- latest inference */}
        <Card className="p-3.5">
          <SectionTitle hint="latest persisted fusion record">
            ★ Latest Inference Result
          </SectionTitle>

          {latestQuery.isError ? (
            <div className="mt-3">
              <ErrorState
                message="No inference available from the backend."
                onRetry={() => latestQuery.refetch()}
              />
            </div>
          ) : latestQuery.isPending ? (
            <p className="mt-6 text-center text-[10px] text-mist-500">Loading latest inference…</p>
          ) : !latestQuery.data ? (
            <div className="mt-3">
              <EmptyState
                message="No inference has been recorded yet."
                hint="This card fills automatically when the pipeline produces its first fusion result."
              />
            </div>
          ) : (
            <LatestInference
              result={latestQuery.data}
              ageSeconds={latestInferenceAgeSeconds}
              stale={inferenceStale}
            />
          )}
        </Card>

        {/* ---------------------------------------- predictions chart */}
        <Card className="p-3.5">
          <SectionTitle hint={`${history.length} fusion records`}>◱ Model Predictions</SectionTitle>

          {historyQuery.isError ? (
            <div className="mt-3">
              <ErrorState
                message="Inference history endpoint unavailable."
                onRetry={() => historyQuery.refetch()}
              />
            </div>
          ) : riskSeries.length < 2 ? (
            <div className="mt-3">
              <EmptyState
                message="No inference data available"
                hint="The chart plots risk score and confidence from persisted fusion records. It stays empty until the pipeline produces more than one result."
              />
            </div>
          ) : (
            <div className="mt-3 space-y-3">
              <div>
                <div className="mb-1 flex justify-between text-[9px] text-mist-500">
                  <span>Risk score over time</span>
                  <span className="font-mono text-mist-400">
                    {Math.min(...riskSeries).toFixed(2)} – {Math.max(...riskSeries).toFixed(2)}
                  </span>
                </div>
                <AxisSparkline values={riskSeries} color="#fb923c" height={64} />
              </div>
              <div>
                <div className="mb-1 flex justify-between text-[9px] text-mist-500">
                  <span>Fusion confidence over time</span>
                  <span className="font-mono text-mist-400">
                    {Math.min(...confidenceSeries).toFixed(2)} –{' '}
                    {Math.max(...confidenceSeries).toFixed(2)}
                  </span>
                </div>
                <AxisSparkline values={confidenceSeries} color="#34d399" height={64} />
              </div>
              <p className="text-[8px] text-mist-600">
                Oldest → newest. Values are read directly from persisted fusion records; no points
                are generated client-side.
              </p>
            </div>
          )}
        </Card>
      </div>

      <div className="grid items-stretch gap-3 xl:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
        {/* ---------------------------------------- history table */}
        <Card className="p-0">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-abyss-600 px-3.5 py-2.5">
            <div>
              <h2 className="text-sm font-semibold text-white">▣ Inference History</h2>
              <p className="text-[8px] text-mist-600">
                Showing {rows.length} records · newest first · {timeRangeLabel}
              </p>
            </div>
            <div className="flex items-center gap-1.5 font-mono text-[8px]">
              <span className="text-signal-400">AUTO-REFRESH 15s</span>
            </div>
          </div>

          {/* filter bar */}
          <div className="grid gap-2 border-b border-abyss-700 px-3 py-2.5 md:grid-cols-3 xl:grid-cols-5">
            <select
              aria-label="Model"
              className={controlClass}
              value={model}
              onChange={(e) => setModel(e.target.value)}
            >
              <option value="">All models</option>
              {availableModules.map((m) => (
                <option key={m} value={m}>
                  {MODULE_LABELS[m as ModuleName] ?? m}
                </option>
              ))}
            </select>
            <select
              aria-label="Result"
              className={controlClass}
              value={result}
              onChange={(e) => setResult(e.target.value)}
            >
              <option value="">All results</option>
              {availableResults.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <select
              aria-label="Device"
              className={controlClass}
              value={device}
              onChange={(e) => setDevice(e.target.value)}
              disabled={availableDevices.length === 0}
              title={
                availableDevices.length === 0
                  ? 'AI inference records are produced by the fusion orchestrator and are not device-scoped'
                  : 'Filter by device'
              }
            >
              <option value="">
                {availableDevices.length === 0 ? 'All devices (not device-scoped)' : 'All devices'}
              </option>
              {availableDevices.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
            <select
              aria-label="Time range"
              className={controlClass}
              value={timeRange}
              onChange={(e) => setTimeRange(e.target.value)}
            >
              {TIME_RANGES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
            <input
              aria-label="Search inferences"
              className={controlClass}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="⌕  Search inferences…"
            />
          </div>

          {detectionQuery.isError ? (
            <div className="p-4">
              <ErrorState message="Inference history unavailable." onRetry={retryAll} />
            </div>
          ) : detectionQuery.isPending ? (
            <p className="p-8 text-center text-xs text-mist-500">Loading inference history…</p>
          ) : rows.length === 0 ? (
            <div className="p-6">
              <EmptyState
                message={
                  detections.length === 0
                    ? 'No inference records available.'
                    : 'No records match the current filters.'
                }
                hint="Rows appear only from persisted AI inference records; nothing is generated in the browser."
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-left">
                <thead>
                  <tr className="border-b border-abyss-700 text-[8px] uppercase tracking-wider text-mist-600">
                    <th className="px-3 py-2 font-normal">Time</th>
                    <th className="px-3 py-2 font-normal">Model</th>
                    <th className="px-3 py-2 font-normal">Result</th>
                    <th className="px-3 py-2 font-normal">Details</th>
                    <th className="px-3 py-2 font-normal">Device</th>
                    <th className="px-3 py-2 text-right font-normal">Confidence</th>
                    <th className="px-3 py-2 font-normal">Risk</th>
                    <th className="px-3 py-2 font-normal">Provenance</th>
                    <th className="px-3 py-2 font-normal">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => {
                    const isSelected = selected?.id === row.id
                    return (
                      <tr
                        key={row.id}
                        onClick={() => setSelectedId(row.id)}
                        className={`cursor-pointer border-b border-abyss-800/70 text-[10px] transition-colors hover:bg-sky-400/5 ${
                          isSelected ? 'bg-sky-400/10' : ''
                        }`}
                      >
                        <td className="whitespace-nowrap px-3 py-2 font-mono text-mist-400">
                          {new Date(row.timestamp).toLocaleString([], {
                            month: 'short',
                            day: '2-digit',
                            hour: '2-digit',
                            minute: '2-digit',
                            second: '2-digit',
                          })}
                        </td>
                        <td className="px-3 py-2 text-mist-200">
                          {MODULE_LABELS[String(row.metadata.module) as ModuleName] ??
                            String(row.metadata.module ?? '—')}
                        </td>
                        <td className="px-3 py-2 text-white">{row.title}</td>
                        <td className="max-w-[220px] truncate px-3 py-2 text-mist-500">
                          {row.description}
                        </td>
                        <td className="px-3 py-2 font-mono text-mist-400">
                          {row.deviceId ?? 'Global'}
                        </td>
                        <td className="px-3 py-2 text-right font-mono text-mist-200">
                          {row.metadata.confidence == null
                            ? '—'
                            : Number(row.metadata.confidence).toFixed(3)}
                        </td>
                        <td
                          className="px-3 py-2 font-mono"
                          style={{ color: RISK_TONE[detectionRiskTier(row)] }}
                        >
                          {detectionRiskTier(row)}
                        </td>
                        <td className="px-3 py-2">
                          <SourceBadge tone={PROVENANCE_TONE[row.provenance]}>
                            {row.provenance}
                          </SourceBadge>
                        </td>
                        <td className="px-3 py-2 text-sky-400">›</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        {/* ---------------------------------------- inference details */}
        <Card className="h-full max-h-[560px] overflow-y-auto p-3.5">
          <SectionTitle hint="selected record">ⓘ Inference Details</SectionTitle>

          {!selected ? (
            <div className="mt-3">
              <EmptyState message="Select an inference record to inspect its evidence." />
            </div>
          ) : (
            <dl className="mt-3 space-y-1.5">
              {(
                [
                  ['Timestamp', new Date(selected.timestamp).toLocaleString()],
                  // AI_DETECTION events are produced by the fusion orchestrator, which
                  // is not device-scoped, so a null deviceId means "global", not missing.
                  ['Device', selected.deviceId ?? 'Global (not device-scoped)'],
                  ['Model', MODULE_LABELS[String(selected.metadata.module) as ModuleName] ?? '—'],
                  ['Sequence', selected.metadata.sequence],
                  ['Risk tier', detectionRiskTier(selected)],
                  ['Risk score', selected.metadata.riskScore],
                  ['Confidence', selected.metadata.confidence],
                  ['Anomaly score', selected.metadata.anomalyScore],
                  ['Processing time', selected.metadata.processingTimeMs],
                  ['Model version', selected.metadata.modelVersion],
                  ['Preliminary', selected.metadata.isPreliminary],
                  ['Result', selected.title],
                  ['Source', selected.source],
                  ['Event ID', selected.id],
                  ['Trace ID', selected.relationshipId],
                ] as [string, unknown][]
              )
                .filter(([, value]) => value != null && value !== '')
                .map(([label, value]) => (
                  <div
                    key={label}
                    className="grid grid-cols-[92px_minmax(0,1fr)] gap-2 text-[10px]"
                  >
                    <dt className="text-mist-500">{label}</dt>
                    <dd className="break-all font-mono text-mist-200">
                      {typeof value === 'number' ? value.toFixed(3) : String(value)}
                    </dd>
                  </div>
                ))}

              <div className="mt-3 border-t border-abyss-700 pt-3">
                <p className="text-[9px] uppercase tracking-widest text-mist-600">Provenance</p>
                <p className="mt-1 text-[10px] text-mist-300">
                  {PROVENANCE_MEANING[selected.provenance]}
                </p>
              </div>

              <div className="mt-3">
                <p className="text-[9px] uppercase tracking-widest text-mist-600">
                  Raw inference payload
                </p>
                <pre className="mt-1 max-h-40 overflow-y-auto whitespace-pre-wrap break-words rounded border border-abyss-700 bg-abyss-950/60 p-2.5 font-mono text-[8px] leading-4 text-mist-300">
                  {JSON.stringify(selected.metadata, null, 2)}
                </pre>
              </div>
            </dl>
          )}
        </Card>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ *
 * Sub-components
 * ------------------------------------------------------------------ */

function EngineStatusCard({
  label,
  insight,
  lastInferenceAt,
  lastConfidence,
  lastSummary,
}: {
  label: string
  insight: EngineInsight | undefined
  lastInferenceAt: string | null
  lastConfidence: number | null
  lastSummary: string
}) {
  if (!insight) {
    return (
      <div className="rounded-lg border border-abyss-700 bg-abyss-900/50 p-2.5">
        <p className="text-[10px] font-semibold text-white">{label}</p>
        <div className="mt-1.5">
          <Unavailable />
        </div>
      </div>
    )
  }

  if (!insight.trained) {
    return (
      <div className="rounded-lg border border-abyss-700 bg-abyss-900/50 p-2.5">
        <div className="flex items-center justify-between">
          <p className="text-[10px] font-semibold text-white">{label}</p>
          <SourceBadge tone="unavailable">Not trained</SourceBadge>
        </div>
        <div className="mt-1.5">
          <Unavailable reason="no trained artifact registered" />
        </div>
      </div>
    )
  }

  const report = insight.report
  const bestModel = report?.best_model
  /* The live /model-insights contract reports precision/recall/f1/roc_auc per
     candidate model. It does not emit an `accuracy` field, so accuracy is shown
     as unavailable rather than substituted with a different metric. */
  const bestMetrics = bestModel ? report?.model_comparison?.[bestModel] : undefined
  const f1 = bestMetrics?.f1
  const f1Tone = f1 == null ? '#64748b' : f1 >= 0.8 ? '#34d399' : '#fbbf24'

  return (
    <div className="rounded-lg border border-abyss-700 bg-abyss-900/50 p-2.5">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[10px] font-semibold text-white">{label}</p>
        <SourceBadge tone={insight.is_preliminary ? 'derived' : 'real'}>
          {insight.is_preliminary ? 'Preliminary' : 'Validated'}
        </SourceBadge>
      </div>

      <div className="mt-1.5 space-y-0.5 text-[9px] text-mist-400">
        <p className="flex justify-between">
          <span>Model</span>
          <span className="font-mono text-mist-200">
            {bestModel ?? insight.model_class ?? UNAVAILABLE}
          </span>
        </p>
        <p className="flex justify-between">
          <span>Version</span>
          <span className="font-mono text-mist-200">{insight.version ?? UNAVAILABLE}</span>
        </p>
        <p className="flex justify-between">
          <span>Accuracy</span>
          <span className="font-mono text-mist-500">{UNAVAILABLE}</span>
        </p>
        <p className="flex justify-between">
          <span>F1 (best)</span>
          <span className="font-mono" style={{ color: f1Tone }}>
            {f1 == null ? UNAVAILABLE : f1.toFixed(3)}
          </span>
        </p>
        <p className="flex justify-between">
          <span>Precision</span>
          <span className="font-mono text-mist-200">
            {bestMetrics?.precision == null ? UNAVAILABLE : bestMetrics.precision.toFixed(3)}
          </span>
        </p>
        <p className="flex justify-between">
          <span>Recall</span>
          <span className="font-mono text-mist-200">
            {bestMetrics?.recall == null ? UNAVAILABLE : bestMetrics.recall.toFixed(3)}
          </span>
        </p>
        <p className="flex justify-between">
          <span>ROC AUC</span>
          <span className="font-mono text-mist-200">
            {bestMetrics?.roc_auc == null ? UNAVAILABLE : bestMetrics.roc_auc.toFixed(3)}
          </span>
        </p>
        <p className="flex justify-between">
          <span>Last inference</span>
          <span className="font-mono text-mist-200">
            {lastInferenceAt ? new Date(lastInferenceAt).toLocaleString() : UNAVAILABLE}
          </span>
        </p>
      </div>

      {lastConfidence != null && (
        <div className="mt-2">
          <ConfidenceBar value={lastConfidence} label="Latest confidence" />
        </div>
      )}

      {lastInferenceAt ? null : <p className="mt-2 text-[8px] text-mist-600">{lastSummary}</p>}

      {insight.preliminary_note && (
        <p className="mt-2 rounded border border-warning-500/30 bg-warning-500/5 px-2 py-1 text-[8px] text-warning-400">
          {insight.preliminary_note}
        </p>
      )}
    </div>
  )
}

function LatestInference({
  result,
  ageSeconds,
  stale,
}: {
  result: FusionResult
  ageSeconds: number | null
  stale: boolean
}) {
  const tone = RISK_TONE[result.overallRisk] ?? '#94a3b8'
  return (
    <div className="mt-3 space-y-3">
      <div
        className="flex flex-wrap items-center gap-3 rounded-lg border px-3 py-2.5"
        style={{ borderColor: `${tone}44`, backgroundColor: `${tone}0f` }}
      >
        <span className="font-mono text-xl font-bold" style={{ color: tone }}>
          {result.overallRisk}
        </span>
        <div className="min-w-0">
          <p className="text-[10px] text-mist-300">
            Trend <span className="font-mono text-white">{result.riskTrend}</span>
          </p>
          <p className="text-[8px] text-mist-600">
            {new Date(result.predictionTimestamp).toLocaleString()} ·{' '}
            {result.fusionLatencyMs.toFixed(1)} ms · {result.fusionStrategy}
          </p>
          {ageSeconds == null ? null : (
            <p className="text-[8px] text-mist-600">
              Record age <span className="font-mono text-mist-400">{formatAge(ageSeconds)}</span>
            </p>
          )}
        </div>
        <span className="ml-auto flex flex-col items-end gap-1">
          <SourceBadge tone={stale ? 'derived' : 'real'}>
            {stale ? 'REAL — persisted, stale' : 'REAL — persisted'}
          </SourceBadge>
        </span>
      </div>

      {stale ? (
        <p className="rounded border border-warning-500/30 bg-warning-500/5 px-2 py-1.5 text-[8px] text-warning-400">
          Newest fusion record is {formatAge(ageSeconds ?? 0)} old. Telemetry may be live while
          inference is not: /fusion/predict runs on demand, so this is the last completed inference,
          not the current risk picture.
        </p>
      ) : null}

      <div className="grid grid-cols-2 gap-2 text-[9px] text-mist-400">
        <p className="flex justify-between">
          <span>Risk score</span>
          <span className="font-mono text-white">{result.riskScore.toFixed(4)}</span>
        </p>
        <p className="flex justify-between">
          <span>Confidence</span>
          <span className="font-mono text-white">{result.overallConfidence.toFixed(4)}</span>
        </p>
      </div>

      <div>
        <p className="mb-1.5 text-[9px] uppercase tracking-widest text-mist-600">
          Per-module outputs
        </p>
        <div className="space-y-2">
          {result.moduleDetails.map((detail) => (
            <div
              key={detail.module}
              className="rounded border border-abyss-700 bg-abyss-950/40 p-2"
            >
              <div className="flex items-center justify-between text-[9px]">
                <span className="text-mist-200">
                  {MODULE_LABELS[detail.module] ?? detail.module}
                </span>
                <span
                  className={
                    detail.available
                      ? detail.is_preliminary
                        ? 'text-warning-400'
                        : 'text-signal-400'
                      : 'text-mist-600'
                  }
                >
                  {detail.available
                    ? detail.is_preliminary
                      ? 'PRELIMINARY'
                      : 'AVAILABLE'
                    : 'UNAVAILABLE'}
                </span>
              </div>
              {detail.available ? (
                <>
                  <div className="mt-1.5">
                    <ConfidenceBar
                      value={detail.confidence ?? 0}
                      label={`${(detail.risk_score ?? 0).toFixed(3)} risk score`}
                    />
                  </div>
                  {detail.raw_summary && (
                    <p className="mt-1 text-[8px] text-mist-500">{detail.raw_summary}</p>
                  )}
                </>
              ) : (
                <div className="mt-1.5">
                  <Unavailable reason={detail.unavailable_reason} />
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {result.reasoning.length > 0 && (
        <div>
          <p className="mb-1 text-[9px] uppercase tracking-widest text-mist-600">Reasoning</p>
          <ul className="space-y-0.5">
            {result.reasoning.map((line, i) => (
              <li key={i} className="text-[9px] text-mist-400">
                · {line}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
