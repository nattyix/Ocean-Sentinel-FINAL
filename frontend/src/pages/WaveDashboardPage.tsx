import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { MPU6050Vessel } from '@/components/hardware/MPU6050Vessel'
import { Reading, SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { TelemetryTimeline } from '@/components/hardware/TelemetryTimeline'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { headingFromField, pitchFromAccel, rollFromAccel } from '@/lib/attitude'
import { apiClient } from '@/lib/apiClient'
import { vectorMagnitude } from '@/lib/hardwareMetrics'
import type { Page, WaveMeasurement } from '@/types/dataset'
import type { TelemetryOut } from '@/types/hardware'

const waveColumns: DataTableColumn<WaveMeasurement>[] = [
  { header: 'Timestamp', accessor: (r) => new Date(r.timestamp).toISOString() },
  { header: 'Station', accessor: (r) => r.station_id },
  { header: 'Wave Ht (m)', accessor: (r) => r.wave_height_m ?? '—', align: 'right' },
  { header: 'Period (s)', accessor: (r) => r.dominant_wave_period_s ?? '—', align: 'right' },
  { header: 'Wind (m/s)', accessor: (r) => r.wind_speed_mps ?? '—', align: 'right' },
  { header: 'Source', accessor: (r) => (r.is_fixture ? `${r.source} (fixture)` : r.source) },
]

type MotionState = 'STABLE' | 'ROTATION' | 'PITCH CHANGE' | 'ROLL CHANGE'

function classifyMotion(row: TelemetryOut, previous?: TelemetryOut): MotionState {
  if (vectorMagnitude(row.gyroscope) > 10) return 'ROTATION'
  if (previous) {
    const pitchDelta = Math.abs(
      (pitchFromAccel(row.accelerometer) ?? 0) - (pitchFromAccel(previous.accelerometer) ?? 0),
    )
    const rollDelta = Math.abs(
      (rollFromAccel(row.accelerometer) ?? 0) - (rollFromAccel(previous.accelerometer) ?? 0),
    )
    if (pitchDelta > 1.5) return 'PITCH CHANGE'
    if (rollDelta > 1.5) return 'ROLL CHANGE'
  }
  return 'STABLE'
}

const motionColumns: DataTableColumn<TelemetryOut>[] = [
  { header: 'Time', accessor: (r) => new Date(r.receivedAt).toLocaleTimeString() },
  { header: 'Seq', accessor: (r) => r.sequence, align: 'right' },
  {
    header: 'Acceleration XYZ',
    accessor: (r) =>
      `${r.accelerometer.x.toFixed(2)}, ${r.accelerometer.y.toFixed(2)}, ${r.accelerometer.z.toFixed(2)}`,
  },
  {
    header: 'Gyroscope XYZ',
    accessor: (r) =>
      `${r.gyroscope.x.toFixed(2)}, ${r.gyroscope.y.toFixed(2)}, ${r.gyroscope.z.toFixed(2)}`,
  },
  { header: 'Derived state', accessor: (r) => classifyMotion(r) },
]

const rangeOptions = [
  { label: '10s', seconds: 10 },
  { label: '30s', seconds: 30 },
  { label: '1m', seconds: 60 },
  { label: '5m', seconds: 300 },
]

export function WaveDashboardPage() {
  const [rangeSeconds, setRangeSeconds] = useState(30)
  const [timelineMode, setTimelineMode] = useState<'acceleration' | 'gyroscope' | 'attitude'>(
    'acceleration',
  )
  const [showFullHistory, setShowFullHistory] = useState(false)
  const { statusQuery, telemetryQuery, packetQuery } = useHardwareInspection()
  const waveQuery = useQuery({
    queryKey: ['wave-measurements'],
    queryFn: () => apiClient.get<Page<WaveMeasurement>>('/api/v1/wave', { pageSize: 50 }),
  })
  const telemetry = telemetryQuery.data ?? []
  const latest = telemetry[0]
  const now = latest ? new Date(latest.receivedAt).getTime() : 0
  const ranged = telemetry
    .filter((row) => now - new Date(row.receivedAt).getTime() <= rangeSeconds * 1000)
    .reverse()
  const roll = latest ? (rollFromAccel(latest.accelerometer) ?? 0) : 0
  const pitch = latest ? (pitchFromAccel(latest.accelerometer) ?? 0) : 0
  const heading = latest ? (headingFromField(latest.magneticField) ?? 0) : 0
  const gyroMagnitude = latest ? vectorMagnitude(latest.gyroscope) : 0
  const accelMagnitude = latest ? vectorMagnitude(latest.accelerometer) : 0
  const currentMotion = latest ? classifyMotion(latest, telemetry[1]) : null
  const activityLevel = gyroMagnitude > 10 ? 'HIGH' : gyroMagnitude > 6 ? 'MODERATE' : 'LOW'
  const elapsed =
    telemetry.length > 1
      ? (new Date(telemetry.at(0)!.receivedAt).getTime() -
          new Date(telemetry.at(-1)!.receivedAt).getTime()) /
        1000
      : 0
  const sampleRate = elapsed > 0 ? (telemetry.length - 1) / elapsed : null
  const missingValues = telemetry.reduce(
    (total, row) =>
      total +
      [...Object.values(row.accelerometer), ...Object.values(row.gyroscope)].filter(
        (value) => !Number.isFinite(value),
      ).length,
    0,
  )
  const events = telemetry
    .slice(0, 8)
    .map((row, index) => ({ row, state: classifyMotion(row, telemetry[index + 1]) }))
  const timelineSeries =
    timelineMode === 'acceleration'
      ? [
          { label: 'Accel X', color: '#5eead4', values: ranged.map((row) => row.accelerometer.x) },
          { label: 'Accel Y', color: '#fbbf24', values: ranged.map((row) => row.accelerometer.y) },
          { label: 'Accel Z', color: '#60a5fa', values: ranged.map((row) => row.accelerometer.z) },
        ]
      : timelineMode === 'gyroscope'
        ? [
            { label: 'Gyro X', color: '#5eead4', values: ranged.map((row) => row.gyroscope.x) },
            { label: 'Gyro Y', color: '#fbbf24', values: ranged.map((row) => row.gyroscope.y) },
            { label: 'Gyro Z', color: '#f87171', values: ranged.map((row) => row.gyroscope.z) },
          ]
        : [
            {
              label: 'Roll',
              color: '#5eead4',
              values: ranged.map((row) => rollFromAccel(row.accelerometer) ?? 0),
            },
            {
              label: 'Pitch',
              color: '#fbbf24',
              values: ranged.map((row) => pitchFromAccel(row.accelerometer) ?? 0),
            },
          ]

  return (
    <div className="flex flex-col gap-6">
      <header className="relative overflow-hidden rounded-xl border border-signal-400/20 bg-gradient-to-br from-abyss-800 via-abyss-900 to-abyss-950 p-5 sm:p-7">
        <div className="absolute right-0 top-0 h-40 w-40 rounded-full bg-signal-400/5 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.3em] text-signal-400">
              Sensor Intelligence
            </p>
            <h1 className="text-2xl font-semibold text-white">Vessel Motion Intelligence</h1>
            <p className="mt-1 text-sm text-mist-400">
              ESP32-001 / MPU6050 / physical telemetry pipeline
            </p>
          </div>
          <div
            className={`flex items-center gap-2 rounded-full border px-3 py-1.5 ${statusQuery.data?.online ? 'border-signal-400/30 bg-signal-400/10 text-signal-400' : 'border-critical-400/30 bg-critical-400/10 text-critical-400'}`}
          >
            <span className="relative flex h-2 w-2">
              {statusQuery.data?.online && (
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-400 opacity-50" />
              )}
              <span
                className={`relative h-2 w-2 rounded-full ${statusQuery.data?.online ? 'bg-signal-400' : 'bg-critical-400'}`}
              />
            </span>
            <span className="text-[10px] font-bold tracking-widest">
              {statusQuery.data?.online ? 'LIVE' : 'OFFLINE'}
            </span>
          </div>
        </div>
        <div className="relative mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <Reading
            label="Acceleration"
            value={latest ? accelMagnitude.toFixed(2) : '—'}
            unit="m/s² · derived"
          />
          <Reading
            label="Angular velocity"
            value={latest ? gyroMagnitude.toFixed(2) : '—'}
            unit="°/s · derived"
          />
          <Reading
            label="Roll / Pitch"
            value={latest ? `${roll.toFixed(1)}° / ${pitch.toFixed(1)}°` : '—'}
          />
          <Reading
            label="Last sample"
            value={latest ? new Date(latest.receivedAt).toLocaleTimeString() : '—'}
          />
          <Reading
            label="Telemetry rate"
            value={sampleRate ? sampleRate.toFixed(2) : '—'}
            unit="Hz · observed"
          />
        </div>
      </header>

      <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <div className="mb-3 flex items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-white">Live Vessel Attitude</p>
              <p className="text-xs text-mist-500">
                Roll and pitch respond to the physical MPU6050
              </p>
            </div>
            <SourceBadge tone="derived">Derived orientation</SourceBadge>
          </div>
          <MPU6050Vessel
            accelerometer={latest?.accelerometer ?? null}
            gyroscope={latest?.gyroscope ?? null}
          />
          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            {[
              ['Roll', `${roll.toFixed(1)}°`],
              ['Pitch', `${pitch.toFixed(1)}°`],
              ['Heading', `${heading.toFixed(0)}°`],
            ].map(([label, value]) => (
              <div key={label} className="rounded border border-abyss-700/50 bg-abyss-900/60 p-2">
                <p className="text-[9px] uppercase tracking-widest text-mist-600">{label}</p>
                <p className="mt-1 font-mono text-sm text-white">{latest ? value : '—'}</p>
              </div>
            ))}
          </div>
        </Card>

        <div className="flex flex-col gap-6">
          <Card>
            <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-mist-500">
              Physical Sensor Activity
            </p>
            <div className="my-5 flex items-center gap-4">
              <span
                className={`h-4 w-4 rounded-full ${currentMotion === 'STABLE' ? 'bg-signal-400 shadow-[0_0_20px_rgba(94,234,212,.5)]' : 'animate-pulse bg-warning-400 shadow-[0_0_20px_rgba(251,191,36,.5)]'}`}
              />
              <div>
                <p className="text-xl font-semibold text-white">
                  {currentMotion ?? 'NO TELEMETRY'}
                </p>
                <p className="text-xs text-mist-500">Derived from the latest real packet</p>
              </div>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between border-t border-abyss-700/50 pt-2">
                <span className="text-mist-500">Gyroscope activity</span>
                <span className="font-mono text-white">{activityLevel}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-mist-500">Acceleration magnitude</span>
                <span className="font-mono text-white">
                  {latest ? `${accelMagnitude.toFixed(2)} m/s²` : '—'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-mist-500">Orientation</span>
                <span className="font-mono text-white">
                  {currentMotion === 'STABLE' ? 'STEADY' : 'CHANGING'}
                </span>
              </div>
            </div>
          </Card>
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm font-medium text-white">Recent Motion Events</p>
              <SourceBadge tone="derived">Derived</SourceBadge>
            </div>
            <div className="space-y-1">
              {events.map(({ row, state }) => (
                <div
                  key={row.id}
                  className="flex items-center justify-between border-b border-abyss-700/40 py-2 text-xs"
                >
                  <span className="font-mono text-mist-500">
                    {new Date(row.receivedAt).toLocaleTimeString()}
                  </span>
                  <span className={state === 'STABLE' ? 'text-signal-400' : 'text-warning-400'}>
                    {state}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-white">Live Motion Timeline</p>
            <p className="text-xs text-mist-500">
              Stored real samples, refreshed with live telemetry
            </p>
          </div>
          <div className="flex flex-wrap gap-1">
            {rangeOptions.map((option) => (
              <button
                key={option.seconds}
                type="button"
                onClick={() => setRangeSeconds(option.seconds)}
                className={`rounded px-2.5 py-1 text-[10px] ${rangeSeconds === option.seconds ? 'bg-signal-400 text-abyss-950' : 'bg-abyss-700/60 text-mist-400 hover:text-white'}`}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>
        <div className="my-4 flex gap-2 border-b border-abyss-700/50 pb-3">
          {(['acceleration', 'gyroscope', 'attitude'] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => setTimelineMode(mode)}
              className={`rounded-md px-3 py-1.5 text-xs capitalize ${timelineMode === mode ? 'bg-abyss-600 text-white' : 'text-mist-500 hover:bg-abyss-800 hover:text-mist-300'}`}
            >
              {mode === 'attitude' ? 'Roll / Pitch' : mode}
            </button>
          ))}
        </div>
        <TelemetryTimeline series={timelineSeries} />
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Sensor Diagnostics</p>
              <p className="text-xs text-mist-500">MPU6050 / real telemetry</p>
            </div>
            <SourceBadge>Real</SourceBadge>
          </div>
          {[
            ['Connection', statusQuery.data?.online ? 'CONNECTED' : 'OFFLINE'],
            ['Sensor health', latest?.sensorStatus.mpu6050?.toUpperCase() ?? 'UNKNOWN'],
            ['Sample rate', sampleRate ? `${sampleRate.toFixed(2)} Hz` : 'UNKNOWN'],
            ['Samples available', telemetry.length.toString()],
            ['Firmware', latest?.firmwareVersion ?? 'UNKNOWN'],
          ].map(([label, value]) => (
            <div
              key={label}
              className="flex justify-between border-b border-abyss-700/40 py-2.5 text-xs"
            >
              <span className="text-mist-500">{label}</span>
              <span className="font-mono text-mist-200">{value}</span>
            </div>
          ))}
        </Card>
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Telemetry Integrity</p>
              <p className="text-xs text-mist-500">Evidence from persisted packets</p>
            </div>
            <SourceBadge tone="derived">Calculated</SourceBadge>
          </div>
          {[
            ['Freshness', statusQuery.data?.online ? 'GOOD' : 'STALE'],
            [
              'Sequence continuity',
              packetQuery.data && packetQuery.data.packetsSent > 1
                ? `${packetQuery.data.packetsLost} inferred lost`
                : 'INSUFFICIENT HISTORY',
            ],
            ['Missing motion values', missingValues.toString()],
            ['Duplicate packets', 'UNAVAILABLE'],
            ['Last sequence', latest?.sequence.toString() ?? 'UNKNOWN'],
          ].map(([label, value]) => (
            <div
              key={label}
              className="flex justify-between border-b border-abyss-700/40 py-2.5 text-xs"
            >
              <span className="text-mist-500">{label}</span>
              <span className="font-mono text-mist-200">{value}</span>
            </div>
          ))}
        </Card>
      </div>

      <div className="rounded-lg border border-warning-500/20 bg-warning-500/5 p-4 text-xs text-warning-300">
        <SourceBadge tone="unavailable">Scientific boundary</SourceBadge>
        <span className="ml-2">
          The MPU6050 measures vessel acceleration and angular velocity. It does not directly
          measure oceanographic wave height.
        </span>
      </div>

      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-white">Recent Physical Telemetry</p>
            <p className="text-xs text-mist-500">
              Showing {showFullHistory ? telemetry.length : Math.min(10, telemetry.length)} real
              samples
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowFullHistory((value) => !value)}
            className="rounded border border-abyss-600 px-3 py-1.5 text-xs text-mist-300 hover:border-signal-400/50 hover:text-white"
          >
            {showFullHistory ? 'Show Latest 10' : 'View Full History'}
          </button>
        </div>
        <DataTable
          columns={motionColumns}
          rows={showFullHistory ? telemetry : telemetry.slice(0, 10)}
          isLoading={telemetryQuery.isLoading}
          rowKey={(r) => r.id}
          emptyLabel="No MPU6050 telemetry stored yet."
        />
      </Card>

      <Card>
        <div className="mb-3 flex items-center gap-2">
          <p className="text-sm font-medium text-white">External Ocean Dataset</p>
          <SourceBadge tone="derived">Separate source</SourceBadge>
        </div>
        <p className="mb-4 text-xs text-mist-500">
          NOAA NDBC buoy readings are scientifically separate from the physical motion sensor.
        </p>
        {waveQuery.isError ? (
          <p className="py-10 text-center text-sm text-critical-400">Failed to load wave data.</p>
        ) : (
          <DataTable
            columns={waveColumns}
            rows={waveQuery.data?.items ?? []}
            isLoading={waveQuery.isLoading}
            rowKey={(r) => r.id}
            emptyLabel="No wave measurements ingested yet."
          />
        )}
      </Card>
    </div>
  )
}
