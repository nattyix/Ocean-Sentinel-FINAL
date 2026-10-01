import { useDeferredValue, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { Card } from '@/components/ui/Card'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { apiClient } from '@/lib/apiClient'
import { HARDWARE_DEVICE_ID, type TelemetryOut, type Vector3 } from '@/types/hardware'
import type {
  SentinelEventType,
  SentinelLogEvent,
  SentinelLogResponse,
  SentinelProvenance,
  SentinelSeverity,
} from '@/types/sentinelLog'

const EVENT_TYPES: SentinelEventType[] = [
  'TELEMETRY',
  'SENSOR',
  'COMMUNICATION',
  'AI_DETECTION',
  'FUSION',
  'COMMAND',
  'ACKNOWLEDGEMENT',
  'SYSTEM',
  'ERROR',
]
const SEVERITIES: SentinelSeverity[] = ['INFO', 'WARNING', 'CRITICAL', 'ERROR']

const eventTone: Record<SentinelEventType, string> = {
  TELEMETRY: '#34d399',
  SENSOR: '#2dd4bf',
  COMMUNICATION: '#38bdf8',
  AI_DETECTION: '#fb923c',
  FUSION: '#3b82f6',
  COMMAND: '#a78bfa',
  ACKNOWLEDGEMENT: '#34d399',
  SYSTEM: '#22d3ee',
  ERROR: '#f43f5e',
}

const eventGlyph: Record<SentinelEventType, string> = {
  TELEMETRY: '↗',
  SENSOR: 'S',
  COMMUNICATION: '↻',
  AI_DETECTION: '!',
  FUSION: '⌘',
  COMMAND: '➤',
  ACKNOWLEDGEMENT: '✓',
  SYSTEM: '◇',
  ERROR: '×',
}

const severityClass: Record<SentinelSeverity, string> = {
  INFO: 'border-sky-400/40 bg-sky-400/10 text-sky-300',
  WARNING: 'border-warning-400/45 bg-warning-400/10 text-warning-300',
  CRITICAL: 'border-critical-400/45 bg-critical-400/10 text-critical-300',
  ERROR: 'border-critical-400/55 bg-critical-500/15 text-critical-300',
}

const provenanceTone = {
  REAL: 'real',
  DERIVED: 'derived',
  SIMULATED: 'simulated',
} as const satisfies Record<SentinelProvenance, 'real' | 'derived' | 'simulated'>

const PROVENANCE_MEANING: Record<SentinelProvenance, string> = {
  REAL: 'REAL - recorded from the physical device or persisted command',
  DERIVED: 'DERIVED - calculated from real records',
  SIMULATED: 'SIMULATED - produced by a demo/test control, not the device',
}

function MiniSparkline({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return <div className="h-7 border-b border-abyss-700" />
  const min = Math.min(...values)
  const span = Math.max(Math.max(...values) - min, 0.001)
  const points = values
    .map(
      (value, index) =>
        `${(index / (values.length - 1)) * 100},${25 - ((value - min) / span) * 21}`,
    )
    .join(' ')
  return (
    <svg
      viewBox="0 0 100 28"
      preserveAspectRatio="none"
      className="h-7 w-full overflow-visible"
      aria-hidden="true"
    >
      <polyline
        points={points}
        fill="none"
        stroke={color}
        strokeWidth="1.8"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  )
}

function SensorCard({
  title,
  unit,
  value,
  history,
  color,
}: {
  title: string
  unit: string
  value?: Vector3
  history: Vector3[]
  color: string
}) {
  return (
    <section className="rounded-lg border border-abyss-600/70 bg-abyss-950/45 p-3">
      <p className="text-[10px] font-semibold" style={{ color }}>
        {title} <span className="font-normal text-mist-500">({unit})</span>
      </p>
      <div className="mt-2 grid grid-cols-[18px_1fr] gap-x-2 text-xs">
        {(['x', 'y', 'z'] as const).map((axis) => (
          <div key={axis} className="contents">
            <span className="py-0.5 font-mono uppercase text-mist-500">{axis}</span>
            <span className="py-0.5 text-right font-mono font-semibold text-white">
              {value ? value[axis].toFixed(2) : '—'}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-2">
        <MiniSparkline values={history.map((point) => point.x)} color={color} />
      </div>
    </section>
  )
}

function Metric({
  label,
  value,
  tone,
  glyph,
}: {
  label: string
  value: string | number
  tone: string
  glyph: string
}) {
  return (
    <div
      className="flex min-w-0 items-center gap-3 rounded-lg border bg-abyss-900/75 px-3 py-2.5"
      style={{ borderColor: `${tone}66` }}
    >
      <span
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold"
        style={{ backgroundColor: `${tone}18`, color: tone }}
      >
        {glyph}
      </span>
      <div className="min-w-0">
        <p className="font-mono text-base font-semibold text-white">{value}</p>
        <p className="truncate text-[9px] text-mist-400">{label}</p>
      </div>
    </div>
  )
}

function DetailPanel({ event }: { event: SentinelLogEvent | null }) {
  if (!event) {
    return (
      <Card className="p-4">
        <h2 className="text-sm font-semibold text-white">Event Details</h2>
        <p className="mt-8 text-center text-xs text-mist-500">
          Select an operational event to inspect its recorded evidence.
        </p>
      </Card>
    )
  }
  const evidenceFields = [
    ['Sequence', event.metadata.sequence],
    ['Command ID', event.metadata.commandId],
    ['Risk tier', event.metadata.riskTier],
    ['Risk score', event.metadata.riskScore],
    ['Confidence', event.metadata.confidence],
    ['Wi-Fi RSSI', event.metadata.wifiRssiDbm],
    ['Firmware', event.metadata.firmwareVersion],
  ].filter((field) => field[1] != null)
  const fields = [
    ['Timestamp', new Date(event.timestamp).toLocaleString()],
    ['Event Type', event.eventType.replace('_', ' ')],
    ['Severity', event.severity],
    ['Provenance', PROVENANCE_MEANING[event.provenance]],
    ['Device', event.deviceId ?? 'Unavailable'],
    ['Source', event.source],
    ['Status', event.status ?? 'Unavailable'],
    ['Event ID', event.id],
    ['Trace ID', event.relationshipId ?? 'Unavailable'],
  ]
  return (
    <Card className="h-full max-h-[390px] overflow-y-auto p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-white">Event Details</h2>
          <p className="mt-3 text-sm font-medium text-white">{event.title}</p>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`rounded border px-2 py-1 font-mono text-[8px] ${severityClass[event.severity]}`}
          >
            {event.severity}
          </span>
          <SourceBadge tone={provenanceTone[event.provenance]}>{event.provenance}</SourceBadge>
        </div>
      </div>
      <p className="mt-2 text-[11px] leading-5 text-mist-400">{event.description}</p>
      <dl className="mt-4 space-y-2">
        {fields.map(([label, value]) => (
          <div key={label} className="grid grid-cols-[76px_minmax(0,1fr)] gap-2 text-[10px]">
            <dt className="text-mist-500">{label}</dt>
            <dd className="break-all font-mono font-medium text-mist-200">{value}</dd>
          </div>
        ))}
      </dl>
      {evidenceFields.length > 0 && (
        <dl className="mt-4 grid grid-cols-2 gap-2">
          {evidenceFields.map(([label, value]) => (
            <div
              key={String(label)}
              className="rounded border border-abyss-700 bg-abyss-950/50 p-2"
            >
              <dt className="text-[8px] uppercase tracking-wider text-mist-600">{String(label)}</dt>
              <dd className="mt-1 break-all font-mono text-[10px] text-white">{String(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="mt-4 min-h-0">
        <p className="text-[9px] uppercase tracking-widest text-mist-600">Description / evidence</p>
        <div className="mt-2 max-h-32 overflow-y-auto rounded border border-abyss-700 bg-abyss-950/60 p-3">
          <pre className="whitespace-pre-wrap break-words font-mono text-[9px] leading-4 text-mist-300">
            {Object.keys(event.metadata).length
              ? JSON.stringify(event.metadata, null, 2)
              : 'No additional metadata recorded.'}
          </pre>
        </div>
      </div>
    </Card>
  )
}

export function SentinelLogPage() {
  const [eventType, setEventType] = useState('')
  const [severity, setSeverity] = useState('')
  const [device, setDevice] = useState('')
  const [source, setSource] = useState('')
  const [timeRange, setTimeRange] = useState('24')
  const [search, setSearch] = useState('')
  const [includeTelemetry, setIncludeTelemetry] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const deferredSearch = useDeferredValue(search)
  const { statusQuery, telemetryQuery } = useHardwareInspection()

  const logQuery = useQuery({
    queryKey: [
      'sentinel-log',
      eventType,
      severity,
      device,
      source,
      timeRange,
      deferredSearch,
      includeTelemetry,
    ],
    queryFn: () => {
      const start =
        timeRange === 'all'
          ? undefined
          : new Date(Date.now() - Number(timeRange) * 3_600_000).toISOString()
      return apiClient.get<SentinelLogResponse>('/api/v1/sentinel-log', {
        limit: 200,
        start,
        event_type: eventType || undefined,
        severity: severity || undefined,
        device_id: device || undefined,
        source: source || undefined,
        search: deferredSearch || undefined,
        include_telemetry: includeTelemetry,
      })
    },
    refetchInterval: 5_000,
  })
  const filterValuesQuery = useQuery({
    queryKey: ['sentinel-log-filter-values'],
    queryFn: () => apiClient.get<SentinelLogResponse>('/api/v1/sentinel-log', { limit: 1 }),
    refetchInterval: 30_000,
  })

  const data = logQuery.data
  const status = statusQuery.data
  const telemetry = telemetryQuery.data ?? []
  const latest = status?.lastTelemetry ?? telemetry[0]
  const statusAvailable = status != null && !statusQuery.isError
  const online = statusAvailable && status.online
  const deviceId = status?.deviceId ?? latest?.deviceId ?? HARDWARE_DEVICE_ID
  const magnetometerModel = latest?.sensorStatus.magnetometer_model || 'Magnetometer'
  const chronological = [...telemetry].reverse()
  const intervals = telemetry.slice(0, 11).flatMap((row, index) => {
    const older = telemetry[index + 1]
    if (!older) return []
    const seconds =
      (new Date(row.receivedAt).getTime() - new Date(older.receivedAt).getTime()) / 1000
    return seconds > 0 ? [seconds] : []
  })
  const telemetryRate = intervals.length
    ? intervals.length / intervals.reduce((sum, value) => sum + value, 0)
    : null
  const selected = data?.items.find((event) => event.id === selectedId) ?? data?.items[0] ?? null
  const relatedEvents = selected?.relationshipId
    ? (data?.items.filter((event) => event.relationshipId === selected.relationshipId) ?? [])
    : []
  const relatedTypes = new Set(relatedEvents.map((event) => event.eventType))
  const latestEvent = (type: SentinelEventType) =>
    relatedEvents.find((event) => event.eventType === type)
  const compactTime = (timestamp?: string) =>
    timestamp
      ? new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : null
  const latestAi = latestEvent('AI_DETECTION')
  const latestFusion = latestEvent('FUSION')
  const latestCommand = latestEvent('COMMAND')
  const latestAcknowledgement = latestEvent('ACKNOWLEDGEMENT')
  const traceStages = [
    [
      'ESP32 Sensors',
      Boolean(latest),
      latest ? 'ACTIVE' : 'UNAVAILABLE',
      compactTime(latest?.receivedAt),
    ],
    [
      'Telemetry',
      Boolean(latest),
      latest ? (online ? 'RECEIVING' : 'STALE') : 'UNAVAILABLE',
      compactTime(latest?.receivedAt),
    ],
    [
      'AI Detection',
      relatedTypes.has('AI_DETECTION'),
      relatedTypes.has('AI_DETECTION') ? 'RECORDED' : 'NO RECORD',
      compactTime(latestAi?.timestamp),
    ],
    [
      'Fusion Intelligence',
      relatedTypes.has('FUSION'),
      relatedTypes.has('FUSION') ? 'RECORDED' : 'NO RECORD',
      compactTime(latestFusion?.timestamp),
    ],
    [
      'Risk Decision',
      relatedTypes.has('FUSION'),
      relatedTypes.has('FUSION') ? 'RECORDED' : 'NO RECORD',
      compactTime(latestFusion?.timestamp),
    ],
    [
      'Command',
      relatedTypes.has('COMMAND'),
      relatedTypes.has('COMMAND') ? 'SENT' : 'NO RECORD',
      compactTime(latestCommand?.timestamp),
    ],
    [
      'ESP32',
      online,
      statusAvailable ? (online ? 'ONLINE' : 'OFFLINE') : 'UNAVAILABLE',
      compactTime(latest?.receivedAt),
    ],
    [
      'Acknowledgement',
      relatedTypes.has('ACKNOWLEDGEMENT'),
      relatedTypes.has('ACKNOWLEDGEMENT') ? 'ACKNOWLEDGED' : 'NO RECORD',
      compactTime(latestAcknowledgement?.timestamp),
    ],
  ] as const
  const timeRangeLabel =
    timeRange === '1'
      ? 'Last 1 hour'
      : timeRange === '24'
        ? 'Last 24 hours'
        : timeRange === '168'
          ? 'Last 7 days'
          : 'All available history'
  const controlClass =
    'min-w-0 rounded-md border border-abyss-600 bg-abyss-950/70 px-3 py-2 text-[10px] text-mist-200 outline-none focus:border-signal-400/60'

  return (
    <div className="flex flex-col gap-3">
      <section className="grid items-center gap-3 xl:grid-cols-[minmax(250px,.9fr)_minmax(0,2.4fr)]">
        <div className="flex items-center gap-3">
          <span className="font-mono text-4xl text-sky-400">⌁</span>
          <div>
            <h1 className="text-2xl font-semibold text-white">Sentinel Log</h1>
            <p className="text-xs text-mist-400">Real-time operational event history</p>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
          <Metric
            label="Events (selected range)"
            value={data?.summary.events ?? '—'}
            tone="#38bdf8"
            glyph="▤"
          />
          <Metric label="Critical" value={data?.summary.critical ?? '—'} tone="#fb7185" glyph="!" />
          <Metric label="Warnings" value={data?.summary.warnings ?? '—'} tone="#fb923c" glyph="▲" />
          <Metric
            label="AI Detections"
            value={data?.summary.aiDetections ?? '—'}
            tone="#a78bfa"
            glyph="AI"
          />
          <Metric label="Commands" value={data?.summary.commands ?? '—'} tone="#22d3ee" glyph="➤" />
          <Metric
            label={deviceId}
            value={!statusAvailable ? 'UNAVAILABLE' : online ? 'ONLINE' : 'STALE'}
            tone={online ? '#34d399' : '#fb7185'}
            glyph="◉"
          />
        </div>
      </section>

      <div className="grid items-stretch gap-3 xl:grid-cols-2">
        <Card className="p-3.5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold text-white">⚙ Hardware Status</h2>
            <span
              className={`rounded border px-2 py-0.5 font-mono text-[9px] ${!statusAvailable ? 'border-mist-500/40 bg-mist-500/10 text-mist-400' : online ? 'border-signal-400/40 bg-signal-400/10 text-signal-400' : 'border-critical-400/40 bg-critical-400/10 text-critical-400'}`}
            >
              {!statusAvailable ? 'UNAVAILABLE' : online ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>
          <div className="mt-3 grid gap-3 sm:grid-cols-[76px_minmax(0,1fr)_minmax(140px,.8fr)]">
            <div className="flex h-28 items-center justify-center rounded-lg border border-abyss-600 bg-gradient-to-b from-abyss-800 to-abyss-950">
              <div className="relative h-20 w-12 rounded border border-warning-400/40 bg-abyss-900">
                <span className="absolute left-1/2 top-3 h-8 w-8 -translate-x-1/2 rounded border border-mist-500 bg-mist-700" />
                <span className="absolute bottom-2 left-1/2 -translate-x-1/2 font-mono text-[7px] text-warning-400">
                  ESP32
                </span>
              </div>
            </div>
            <div>
              <p className="text-sm font-semibold text-white">{deviceId}</p>
              <p
                className={`mt-1 flex items-center gap-1.5 text-[10px] ${online ? 'text-signal-400' : 'text-critical-400'}`}
              >
                <span
                  key={latest?.sequence}
                  className={`telemetry-live-burst h-2 w-2 rounded-full ${online ? 'bg-signal-400' : 'bg-critical-400'}`}
                />
                {online ? 'Receiving telemetry…' : 'Telemetry stale'}
              </p>
              <div className="mt-3 space-y-2 text-[10px]">
                <p className="flex justify-between">
                  <span className="text-mist-500">Wi-Fi (observed)</span>
                  <span className={online ? 'text-signal-400' : 'text-critical-400'}>
                    {latest?.wifiRssiDbm == null ? 'No data' : `${latest.wifiRssiDbm} dBm`}
                  </span>
                </p>
                <p className="flex justify-between">
                  <span className="text-mist-500">MPU6050</span>
                  <span
                    className={
                      latest?.sensorStatus.mpu6050 === 'ok'
                        ? 'text-signal-400'
                        : 'text-critical-400'
                    }
                  >
                    {latest?.sensorStatus.mpu6050.toUpperCase() ?? 'UNAVAILABLE'}
                  </span>
                </p>
                <p className="flex justify-between">
                  <span className="text-mist-500">{magnetometerModel}</span>
                  <span
                    className={
                      latest?.sensorStatus.magnetometer === 'ok'
                        ? 'text-signal-400'
                        : 'text-critical-400'
                    }
                  >
                    {latest?.sensorStatus.magnetometer.toUpperCase() ?? 'UNAVAILABLE'}
                  </span>
                </p>
              </div>
            </div>
            <div className="divide-y divide-abyss-700 rounded-md border border-abyss-700 bg-abyss-950/50 px-3 text-[10px]">
              {[
                [
                  'Last packet',
                  status?.secondsSinceLastSeen == null
                    ? 'Unavailable'
                    : `${status.secondsSinceLastSeen.toFixed(1)}s ago`,
                ],
                ['Sequence', latest?.sequence ?? 'Unavailable'],
                [
                  'Telemetry rate',
                  telemetryRate == null ? 'Unavailable' : `${telemetryRate.toFixed(2)} Hz`,
                ],
                [
                  'Uptime',
                  latest
                    ? `${Math.floor(latest.uptimeS / 3600)}h ${Math.floor((latest.uptimeS % 3600) / 60)}m`
                    : 'Unavailable',
                ],
              ].map(([label, value]) => (
                <p key={label} className="flex justify-between gap-3 py-2">
                  <span className="text-mist-500">{label}</span>
                  <span className="font-mono text-white">{value}</span>
                </p>
              ))}
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1 overflow-x-auto border-t border-abyss-700 pt-3">
            {[
              'ESP32',
              'MPU6050',
              magnetometerModel,
              'Wi-Fi',
              'FastAPI',
              'Event records',
              'Sentinel Log',
            ].map((stage, index, stages) => (
              <div key={stage} className="contents">
                <span className="shrink-0 rounded border border-signal-400/20 bg-signal-400/5 px-2 py-1 text-[7px] uppercase tracking-wider text-signal-400">
                  {stage}
                </span>
                {index < stages.length - 1 && <span className="text-[8px] text-sky-500">→</span>}
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-3.5">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-xs font-semibold text-white">
              ♟ Live Sensor Telemetry{' '}
              <span className="font-normal text-mist-500">(Real Hardware Data)</span>
            </h2>
            <SourceBadge>Live</SourceBadge>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <SensorCard
              title="Accelerometer"
              unit="m/s²"
              value={latest?.accelerometer}
              history={chronological.map((row: TelemetryOut) => row.accelerometer)}
              color="#34d399"
            />
            <SensorCard
              title="Gyroscope"
              unit="°/s"
              value={latest?.gyroscope}
              history={chronological.map((row: TelemetryOut) => row.gyroscope)}
              color="#fb923c"
            />
            <SensorCard
              title="Magnetic Field"
              unit="µT"
              value={latest?.magneticField}
              history={chronological.map((row: TelemetryOut) => row.magneticField)}
              color="#a78bfa"
            />
          </div>
        </Card>

        <Card className="p-3.5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold text-white">
              Decision Trace{' '}
              <span className="font-normal text-sky-400">
                ({selected ? 'Selected Event Group' : 'Awaiting Selection'})
              </span>
            </h2>
            <span
              className={`h-2 w-2 rounded-full ${online ? 'bg-signal-400' : 'bg-critical-400'}`}
            />
          </div>
          <div className="mt-3 space-y-0.5">
            {traceStages.map(([label, active, state, timestamp], index) => (
              <div key={label}>
                <div
                  className={`flex items-center gap-2 rounded-md border px-2 py-1 ${active ? 'border-signal-400/25 bg-signal-400/5' : 'border-abyss-700 bg-abyss-950/35'}`}
                >
                  <span
                    className={`flex h-7 w-7 items-center justify-center rounded-full border text-[10px] ${active ? 'border-signal-400/40 bg-signal-400/10 text-signal-400' : 'border-sky-500/30 bg-sky-500/10 text-sky-400'}`}
                  >
                    {index + 1}
                  </span>
                  <span className="min-w-0 flex-1 text-[10px] font-medium text-mist-200">
                    {label}
                    <span className="mt-0.5 block font-mono text-[7px] text-mist-600">
                      {timestamp ?? 'No record in view'}
                    </span>
                  </span>
                  <span
                    className={`rounded border px-1.5 py-0.5 font-mono text-[7px] ${active ? 'border-signal-400/35 text-signal-400' : 'border-abyss-600 text-mist-600'}`}
                  >
                    {state}
                  </span>
                </div>
                {index < traceStages.length - 1 && (
                  <div
                    className={`ml-[21px] h-1 border-l ${active && traceStages[index + 1]?.[1] ? 'border-signal-400/60' : 'border-abyss-600'}`}
                  />
                )}
              </div>
            ))}
          </div>
          <p className="mt-3 text-[8px] leading-3 text-mist-600">
            {selected
              ? 'Record stages below are limited to the selected event group. Hardware and telemetry-link stages are read from the live API. Events without a matching record show NO RECORD instead of an inferred value.'
              : 'Select an event to view its recorded stages. Hardware and telemetry-link stages are read from the live API.'}
          </p>
        </Card>

        <DetailPanel event={selected} />

        <Card className="p-2.5 xl:col-span-2">
          <div className="grid gap-2 md:grid-cols-3 xl:grid-cols-[1fr_1fr_1fr_1fr_1fr_1.8fr]">
            <select
              aria-label="Event type"
              className={controlClass}
              value={eventType}
              onChange={(event) => setEventType(event.target.value)}
            >
              <option value="">All event types</option>
              {EVENT_TYPES.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
            <select
              aria-label="Severity"
              className={controlClass}
              value={severity}
              onChange={(event) => setSeverity(event.target.value)}
            >
              <option value="">All severity</option>
              {SEVERITIES.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
            <select
              aria-label="Device"
              className={controlClass}
              value={device}
              onChange={(event) => setDevice(event.target.value)}
            >
              <option value="">All devices</option>
              {filterValuesQuery.data?.devices.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
            <select
              aria-label="Source"
              className={controlClass}
              value={source}
              onChange={(event) => setSource(event.target.value)}
            >
              <option value="">All sources</option>
              {filterValuesQuery.data?.sources.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
            <select
              aria-label="Time range"
              className={controlClass}
              value={timeRange}
              onChange={(event) => setTimeRange(event.target.value)}
            >
              <option value="1">Last 1 hour</option>
              <option value="24">Last 24 hours</option>
              <option value="168">Last 7 days</option>
              <option value="all">All available</option>
            </select>
            <input
              aria-label="Search events"
              className={controlClass}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="⌕  Search events…"
            />
          </div>
          <label className="mt-2 flex w-fit cursor-pointer items-center gap-2 px-1 text-[9px] text-mist-500">
            <input
              type="checkbox"
              checked={includeTelemetry}
              onChange={(event) => setIncludeTelemetry(event.target.checked)}
              className="accent-teal-400"
            />
            Include every routine telemetry receipt
          </label>
        </Card>

        <Card className="self-start p-0 xl:col-span-2">
          <div className="flex items-center justify-between border-b border-abyss-600 px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-white">▣ Event Timeline</h2>
              <p className="mt-0.5 text-[8px] text-mist-600">
                Showing {data?.items.length ?? 0} events · Newest first · {timeRangeLabel}
              </p>
            </div>
            <div className="flex items-center gap-2 font-mono text-[8px]">
              <span className="text-signal-400">LIVE ●</span>
              <span className="text-mist-600">Auto-refreshes every 5 seconds</span>
            </div>
          </div>
          {logQuery.isError ? (
            <p className="p-8 text-center text-xs text-critical-300">
              Unable to load operational events.
            </p>
          ) : logQuery.isPending ? (
            <p className="p-8 text-center text-xs text-mist-500">Loading operational history…</p>
          ) : !data?.items.length ? (
            <div className="p-10 text-center">
              <p className="text-sm text-white">No operational events recorded yet.</p>
              <p className="mt-1 text-xs text-mist-500">
                The hardware panels remain live while the selected event view is empty.
              </p>
            </div>
          ) : (
            <div className="px-2 pb-2">
              {data.items.map((event, index) => {
                const selectedEvent = selected?.id === event.id
                return (
                  <button
                    key={event.id}
                    onClick={() => setSelectedId(event.id)}
                    className={`group relative grid w-full grid-cols-[72px_34px_minmax(110px,.7fr)_minmax(180px,1.6fr)_auto] items-center gap-2 border-b border-abyss-700/70 px-2 py-2 text-left last:border-0 hover:bg-sky-400/5 ${selectedEvent ? 'bg-sky-400/8' : ''}`}
                  >
                    {selectedEvent && (
                      <span className="absolute inset-y-0 left-0 w-0.5 bg-sky-400" />
                    )}
                    <time className="font-mono text-[10px] text-mist-400">
                      {new Date(event.timestamp).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </time>
                    <span
                      className="relative flex h-7 w-7 items-center justify-center rounded-full border text-[9px] font-bold"
                      style={{
                        borderColor: eventTone[event.eventType],
                        backgroundColor: `${eventTone[event.eventType]}18`,
                        color: eventTone[event.eventType],
                      }}
                    >
                      {eventGlyph[event.eventType]}
                      {index < data.items.length - 1 && (
                        <span className="absolute left-1/2 top-7 h-6 -translate-x-1/2 border-l border-sky-500/35" />
                      )}
                    </span>
                    <span
                      className="text-[9px] font-semibold"
                      style={{ color: eventTone[event.eventType] }}
                    >
                      {event.eventType.replace('_', ' ')}
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-[11px] font-medium text-white">
                        {event.title}
                      </span>
                      <span className="block truncate text-[9px] text-mist-500">
                        {event.description}
                      </span>
                      <span className="mt-0.5 block truncate font-mono text-[8px] text-mist-600">
                        {event.metadata.sequence != null &&
                          `Sequence ${String(event.metadata.sequence)} · `}
                        {event.metadata.commandId != null &&
                          `Command #${String(event.metadata.commandId)} · `}
                        {event.relationshipId ?? event.id}
                      </span>
                    </span>
                    <span className="flex items-center justify-end gap-2">
                      <span className="hidden rounded border border-abyss-600 px-2 py-1 font-mono text-[8px] text-mist-300 2xl:inline">
                        {event.deviceId ?? event.source}
                      </span>
                      <span
                        className={`rounded border px-2 py-1 font-mono text-[8px] ${severityClass[event.severity]}`}
                      >
                        {event.severity}
                      </span>
                      <SourceBadge tone={provenanceTone[event.provenance]}>
                        {event.provenance}
                      </SourceBadge>
                      <span className="text-sky-400">›</span>
                    </span>
                  </button>
                )
              })}
              {data.hasMore && (
                <p className="py-2 text-center text-[9px] text-mist-600">
                  More records exist. Narrow the filters to inspect them.
                </p>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
