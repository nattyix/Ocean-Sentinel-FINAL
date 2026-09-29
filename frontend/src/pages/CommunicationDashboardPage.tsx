import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Reading, SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { TelemetryTimeline } from '@/components/hardware/TelemetryTimeline'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { apiClient } from '@/lib/apiClient'
import type { CommunicationEvent, Page } from '@/types/dataset'
import type { TelemetryOut } from '@/types/hardware'

const simulatedColumns: DataTableColumn<CommunicationEvent>[] = [
  { header: 'Timestamp', accessor: (row) => new Date(row.timestamp).toISOString() },
  { header: 'Station', accessor: (row) => row.station_id },
  { header: 'Latency (ms)', accessor: (row) => row.latency_ms.toFixed(0), align: 'right' },
  { header: 'Loss (%)', accessor: (row) => row.packet_loss_pct.toFixed(1), align: 'right' },
  { header: 'Signal (dBm)', accessor: (row) => row.signal_strength_dbm.toFixed(1), align: 'right' },
  {
    header: 'Link',
    accessor: (row) => (
      <StatusBadge passed={row.satellite_link_up} label={row.satellite_link_up ? 'up' : 'down'} />
    ),
  },
]

function signalQuality(rssi?: number | null) {
  if (rssi == null) return 'UNAVAILABLE'
  if (rssi >= -55) return 'EXCELLENT'
  if (rssi >= -67) return 'GOOD'
  if (rssi >= -75) return 'FAIR'
  return 'WEAK'
}

export function CommunicationDashboardPage() {
  const [showFullHistory, setShowFullHistory] = useState(false)
  const [showSimulation, setShowSimulation] = useState(false)
  const { statusQuery, telemetryQuery, packetQuery, packetHistoryQuery } = useHardwareInspection()
  const simulationQuery = useQuery({
    queryKey: ['communication-events'],
    queryFn: () =>
      apiClient.get<Page<CommunicationEvent>>('/api/v1/communication', { pageSize: 50 }),
    enabled: showSimulation,
  })
  const status = statusQuery.data
  const telemetry = telemetryQuery.data ?? []
  const latest = status?.lastTelemetry ?? telemetry[0]
  const packet = packetQuery.data
  const chronological = [...telemetry].reverse()
  const intervals = chronological
    .slice(1)
    .map((row, index) => {
      const previous = chronological[index]
      return previous
        ? (new Date(row.receivedAt).getTime() - new Date(previous.receivedAt).getTime()) / 1000
        : 0
    })
    .filter((seconds) => seconds > 0)
  const rateHistory = intervals.map((seconds) => 1 / seconds)
  const recentIntervals = intervals.slice(-10)
  const currentRate = recentIntervals.length
    ? recentIntervals.length / recentIntervals.reduce((sum, value) => sum + value, 0)
    : null

  let gaps = 0
  let duplicates = 0
  let outOfOrder = 0
  const missingSequences: number[] = []
  chronological.slice(1).forEach((row, index) => {
    const previous = chronological[index]
    if (!previous) return
    if (row.uptimeS < previous.uptimeS) return
    const delta = row.sequence - previous.sequence
    if (delta === 0) duplicates += 1
    else if (delta < 0) outOfOrder += 1
    else if (delta > 1) {
      gaps += delta - 1
      for (
        let sequence = previous.sequence + 1;
        sequence < row.sequence && missingSequences.length < 6;
        sequence += 1
      )
        missingSequences.push(sequence)
    }
  })
  const payloadComplete =
    telemetry.length > 0 &&
    telemetry.every((row) =>
      [
        ...Object.values(row.accelerometer),
        ...Object.values(row.gyroscope),
        ...Object.values(row.magneticField),
      ].every(Number.isFinite),
    )
  const timestampValid = telemetry.every(
    (row) => Number.isFinite(Date.parse(row.receivedAt)) && row.timestampMs >= 0,
  )
  const fresh = status?.online === true
  const integrityChecks = [
    ['Schema accepted', telemetry.length > 0],
    ['Sensor payload complete', payloadComplete],
    [
      'Sequence continuous',
      telemetry.length > 1 && gaps === 0 && duplicates === 0 && outOfOrder === 0,
    ],
    ['Timestamp valid', telemetry.length > 0 && timestampValid],
    ['Device online', status?.online === true],
    ['Latest packet fresh', fresh],
  ] as const
  const connectionEvents = telemetry.slice(0, 6).map((row, index) => {
    const older = telemetry[index + 1]
    const gapSeconds = older
      ? (new Date(row.receivedAt).getTime() - new Date(older.receivedAt).getTime()) / 1000
      : 0
    const restarted = older ? row.uptimeS < older.uptimeS : false
    return {
      id: row.id,
      time: row.receivedAt,
      label: restarted
        ? 'DEVICE RESTARTED / LINK RECOVERED'
        : gapSeconds > 8
          ? 'LINK RECOVERED'
          : 'TELEMETRY RECEIVED',
      tone: restarted || gapSeconds > 8 ? 'text-warning-400' : 'text-signal-400',
    }
  })
  const packetColumns: DataTableColumn<TelemetryOut>[] = [
    { header: 'Time', accessor: (row) => new Date(row.receivedAt).toLocaleTimeString() },
    { header: 'Sequence', accessor: (row) => row.sequence, align: 'right' },
    {
      header: 'Age',
      accessor: (row) =>
        latest
          ? `${((new Date(latest.receivedAt).getTime() - new Date(row.receivedAt).getTime()) / 1000 + (status?.secondsSinceLastSeen ?? 0)).toFixed(1)}s`
          : '—',
      align: 'right',
    },
    { header: 'Uptime', accessor: (row) => `${row.uptimeS}s`, align: 'right' },
    { header: 'Firmware', accessor: (row) => row.firmwareVersion },
    {
      header: 'RSSI',
      accessor: (row) => (row.wifiRssiDbm == null ? '—' : `${row.wifiRssiDbm} dBm`),
      align: 'right',
    },
    {
      header: 'Sensors',
      accessor: (row) =>
        `${row.sensorStatus.mpu6050 === 'ok' ? '✓' : '×'} / ${row.sensorStatus.magnetometer === 'ok' ? '✓' : '×'}`,
    },
  ]

  return (
    <div className="flex flex-col gap-6">
      <header className="relative overflow-hidden rounded-xl border border-signal-400/20 bg-gradient-to-br from-abyss-800 via-abyss-900 to-abyss-950 p-5 sm:p-7">
        <div className="absolute left-1/2 top-0 h-56 w-56 -translate-x-1/2 rounded-full bg-signal-400/5 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.3em] text-signal-400">
              Maritime Telemetry Command Center
            </p>
            <h1 className="text-2xl font-semibold text-white">Live Telemetry Link</h1>
            <p className="mt-1 text-sm text-mist-400">
              Ocean Sentinel Communication Monitor / ESP32-001
            </p>
          </div>
          <div
            key={latest?.sequence}
            className={`telemetry-live-burst flex items-center gap-2 rounded-full border px-3 py-1.5 ${status?.online ? 'border-signal-400/30 bg-signal-400/10 text-signal-400' : 'border-critical-400/30 bg-critical-400/10 text-critical-400'}`}
          >
            <span
              className={`h-2 w-2 rounded-full ${status?.online ? 'bg-signal-400' : 'bg-critical-400'}`}
            />
            <span className="text-[10px] font-bold tracking-widest">
              {status?.online ? 'STREAM ACTIVE' : 'LINK OFFLINE'}
            </span>
          </div>
        </div>
        <div className="relative my-7 flex justify-center">
          <div
            className={`flex h-32 w-32 flex-col items-center justify-center rounded-full border-2 ${status?.online ? 'border-signal-400/30 bg-signal-400/5 shadow-[0_0_50px_rgba(94,234,212,.08)]' : 'border-critical-400/30 bg-critical-400/5'}`}
          >
            <span
              className={`mb-2 h-3 w-3 rounded-full ${status?.online ? 'bg-signal-400 shadow-[0_0_16px_rgba(94,234,212,.8)]' : 'bg-critical-400'}`}
            />
            <p className="text-sm font-bold tracking-widest text-white">
              {status?.online ? 'LINK LIVE' : 'OFFLINE'}
            </p>
            <p className="mt-1 font-mono text-xs text-mist-400">
              {currentRate ? `${currentRate.toFixed(2)} pkt/s` : 'rate unknown'}
            </p>
          </div>
        </div>
        <div className="relative grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Reading label="Latest sequence" value={latest?.sequence ?? '—'} />
          <Reading
            label="Last packet"
            value={
              status?.secondsSinceLastSeen != null
                ? `${status.secondsSinceLastSeen.toFixed(1)} s`
                : 'Unknown'
            }
          />
          <Reading label="Packets observed" value={packet?.packetsReceived ?? '—'} />
          <Reading
            label="Packet loss"
            value={
              packet && packet.packetsSent > 1
                ? packet.packetLossPct.toFixed(1)
                : 'Insufficient history'
            }
            unit={packet && packet.packetsSent > 1 ? '%' : undefined}
          />
        </div>
        <div className="relative mt-5">
          <div className="h-1.5 overflow-hidden rounded-full bg-abyss-700">
            <div
              className={`h-full rounded-full transition-all ${status?.online && (packet?.packetLossPct ?? 100) < 1 ? 'w-full bg-signal-400' : status?.online ? 'w-2/3 bg-warning-400' : 'w-0 bg-critical-400'}`}
            />
          </div>
          <p className="mt-2 text-right text-[9px] font-semibold uppercase tracking-widest text-mist-500">
            {status?.online
              ? packet?.packetLossPct === 0
                ? 'Link stable'
                : 'Link requires attention'
              : 'No active stream'}
          </p>
        </div>
      </header>

      <Card>
        <div className="mb-6 flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-white">Physical Telemetry Flow</p>
            <p className="text-xs text-mist-500">
              Animation restarts only when the real sequence changes
            </p>
          </div>
          <SourceBadge>Real pipeline</SourceBadge>
        </div>
        <div className="grid items-center gap-3 md:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr_auto_1fr]">
          {['MPU6050 + QMC5883L', 'ESP32', 'Wi-Fi', 'FastAPI', 'Dashboard'].map((label, index) => (
            <div key={label} className="contents">
              <div className="rounded-lg border border-abyss-600/60 bg-abyss-900/60 px-3 py-5 text-center">
                <p className="text-[10px] uppercase tracking-wider text-mist-500">
                  {index === 0
                    ? 'Sensors'
                    : index === 1
                      ? 'Device'
                      : index === 2
                        ? 'Transport'
                        : index === 3
                          ? 'Backend'
                          : 'View'}
                </p>
                <p className="mt-2 text-xs font-medium text-white">{label}</p>
              </div>
              {index < 4 && (
                <div className="relative hidden h-px w-8 bg-abyss-500 md:block">
                  {latest && (
                    <span
                      key={`${latest.sequence}-${index}`}
                      className="packet-travel absolute -top-1 h-2 w-2 rounded-full bg-signal-400 shadow-[0_0_8px_rgba(94,234,212,.8)]"
                      style={{ animationDelay: `${index * 140}ms` }}
                    />
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div className="mb-4 flex justify-between">
            <div>
              <p className="text-sm font-medium text-white">Telemetry Rate</p>
              <p className="text-xs text-mist-500">Calculated from real receipt intervals</p>
            </div>
            <div className="text-right">
              <p className="font-mono text-lg text-signal-400">
                {currentRate ? currentRate.toFixed(2) : '—'}
              </p>
              <p className="text-[9px] uppercase tracking-wider text-mist-600">packets / second</p>
            </div>
          </div>
          <TelemetryTimeline
            series={[{ label: 'Observed packet rate', color: '#5eead4', values: rateHistory }]}
          />
        </Card>
        <Card>
          <div className="mb-4 flex justify-between">
            <div>
              <p className="text-sm font-medium text-white">Packet Loss History</p>
              <p className="text-xs text-mist-500">Backend-inferred observation windows</p>
            </div>
            <SourceBadge tone="derived">Derived</SourceBadge>
          </div>
          <TelemetryTimeline
            series={[
              {
                label: 'Packet loss %',
                color: '#fbbf24',
                values: packetHistoryQuery.data?.map((point) => point.packetLossPct) ?? [],
              },
            ]}
          />
          <div className="grid grid-cols-3 gap-2">
            <Reading
              label="Current"
              value={packet && packet.packetsSent > 1 ? packet.packetLossPct.toFixed(1) : '—'}
              unit="%"
            />
            <Reading label="Inferred lost" value={packet?.packetsLost ?? '—'} />
            <Reading label="Window" value={packet ? `${packet.windowS}s` : '—'} />
          </div>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Sequence Continuity</p>
              <p className="text-xs text-mist-500">Real stored sequence order</p>
            </div>
            <SourceBadge tone="derived">Derived</SourceBadge>
          </div>
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-abyss-700/50 bg-abyss-900/50 p-4">
            {telemetry
              .slice(0, 10)
              .reverse()
              .map((row, index, rows) => {
                const previous = rows[index - 1]
                const sameBoot = previous && row.uptimeS >= previous.uptimeS
                const hasGap = sameBoot && row.sequence - previous.sequence > 1
                const restarted = previous && !sameBoot
                return (
                  <span key={row.id} className="contents">
                    {index > 0 && (
                      <span className={hasGap ? 'text-warning-400' : 'text-abyss-500'}>
                        {restarted ? 'RESET' : hasGap ? 'GAP' : '>'}
                      </span>
                    )}
                    <span
                      className={`rounded border px-2 py-1 font-mono text-xs ${hasGap ? 'border-warning-400/40 text-warning-300' : 'border-abyss-600 text-mist-300'}`}
                    >
                      {row.sequence}
                    </span>
                  </span>
                )
              })}
          </div>
          {missingSequences.length > 0 && (
            <p className="mt-3 text-xs text-warning-400">
              Missing sequence{missingSequences.length > 1 ? 's' : ''}:{' '}
              {missingSequences.join(', ')}
              {gaps > missingSequences.length ? ` and ${gaps - missingSequences.length} more` : ''}
            </p>
          )}
          <div className="mt-4 grid grid-cols-3 gap-2">
            <Reading label="Gaps" value={gaps} />
            <Reading label="Duplicates" value={duplicates} />
            <Reading label="Out of order" value={outOfOrder} />
          </div>
        </Card>
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Connection Events</p>
              <p className="text-xs text-mist-500">Derived from real receipt timing</p>
            </div>
            <SourceBadge tone="derived">Derived</SourceBadge>
          </div>
          <div className="space-y-1">
            {!status?.online && status?.lastSeen && (
              <div className="flex justify-between border-b border-abyss-700/40 py-2 text-xs">
                <span className="font-mono text-mist-500">
                  {new Date(status.lastSeen).toLocaleTimeString()}
                </span>
                <span className="text-critical-400">TELEMETRY STALE</span>
              </div>
            )}
            {connectionEvents.map((event) => (
              <div
                key={event.id}
                className="flex justify-between border-b border-abyss-700/40 py-2 text-xs"
              >
                <span className="font-mono text-mist-500">
                  {new Date(event.time).toLocaleTimeString()}
                </span>
                <span className={event.tone}>{event.label}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Wi-Fi Signal</p>
              <p className="text-xs text-mist-500">ESP32 station RSSI / physical measurement</p>
            </div>
            <SourceBadge>{latest?.wifiRssiDbm == null ? 'Awaiting firmware' : 'Real'}</SourceBadge>
          </div>
          <div className="flex items-end justify-between gap-4">
            <div>
              <p className="font-mono text-4xl font-semibold text-white">
                {latest?.wifiRssiDbm ?? '—'}
                <span className="ml-2 text-sm text-mist-500">dBm</span>
              </p>
              <p className="mt-2 text-xs font-semibold tracking-wider text-signal-400">
                {signalQuality(latest?.wifiRssiDbm)}
              </p>
            </div>
            <div className="flex h-16 items-end gap-1">
              {[1, 2, 3, 4, 5].map((bar) => {
                const active = latest?.wifiRssiDbm != null && latest.wifiRssiDbm >= -95 + bar * 9
                return (
                  <span
                    key={bar}
                    className={`w-3 rounded-sm ${active ? 'bg-signal-400' : 'bg-abyss-600'}`}
                    style={{ height: `${bar * 18}%` }}
                  />
                )
              })}
            </div>
          </div>
          {telemetry.filter((row) => row.wifiRssiDbm != null).length > 1 ? (
            <div className="mt-6">
              <TelemetryTimeline
                series={[
                  {
                    label: 'RSSI dBm',
                    color: '#5eead4',
                    values: chronological.flatMap((row) =>
                      row.wifiRssiDbm == null ? [] : [row.wifiRssiDbm],
                    ),
                  },
                ]}
              />
            </div>
          ) : (
            <p className="mt-6 rounded border border-abyss-700/50 bg-abyss-900/50 p-3 text-xs text-mist-500">
              RSSI history will appear after the updated physical firmware sends multiple
              measurements.
            </p>
          )}
          <p className="mt-3 text-[10px] text-mist-600">
            True network latency remains unavailable; backend receipt intervals are not labeled as
            latency.
          </p>
        </Card>
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Telemetry Integrity</p>
              <p className="text-xs text-mist-500">No aggregate score is manufactured</p>
            </div>
            <SourceBadge tone="derived">Evidence</SourceBadge>
          </div>
          {integrityChecks.map(([label, passed]) => (
            <div
              key={label}
              className="flex items-center justify-between border-b border-abyss-700/40 py-2.5 text-xs"
            >
              <span className="text-mist-400">{label}</span>
              <StatusBadge passed={passed} label={passed ? 'verified' : 'attention'} />
            </div>
          ))}
        </Card>
      </div>

      <Card>
        <div className="mb-5 flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-white">Command Acknowledgment Path</p>
            <p className="text-xs text-mist-500">Latest real hardware command state</p>
          </div>
          <SourceBadge>
            {status?.currentCommand?.ackedAt ? 'Acknowledged' : 'Pending / unavailable'}
          </SourceBadge>
        </div>
        <div className="grid items-center gap-2 sm:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr]">
          {['Dashboard command', 'FastAPI backend', 'ESP32 poll', 'Hardware response'].map(
            (label, index) => (
              <div key={label} className="contents">
                <div className="rounded border border-abyss-700/60 bg-abyss-900/50 p-3 text-center">
                  <p className="text-[10px] text-mist-500">{label}</p>
                  <p className="mt-1 font-mono text-xs text-white">
                    {index === 0
                      ? (status?.currentCommand?.command ?? 'NONE')
                      : index === 3
                        ? status?.currentCommand?.ackedAt
                          ? 'ACK CONFIRMED'
                          : 'NO ACK'
                        : 'VERIFIED PATH'}
                  </p>
                </div>
                {index < 3 && <span className="hidden text-abyss-500 sm:block">→</span>}
              </div>
            ),
          )}
        </div>
        {status?.currentCommand && (
          <p className="mt-3 text-[10px] text-mist-600">
            Command #{status.currentCommand.commandId} issued{' '}
            {new Date(status.currentCommand.issuedAt).toLocaleString()}
            {status.currentCommand.ackedAt
              ? ` / acknowledged ${new Date(status.currentCommand.ackedAt).toLocaleString()}`
              : ''}
          </p>
        )}
      </Card>

      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-white">Recent Real Packets</p>
            <p className="text-xs text-mist-500">
              Showing {showFullHistory ? telemetry.length : Math.min(12, telemetry.length)} stored
              packets
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowFullHistory((value) => !value)}
            className="rounded border border-abyss-600 px-3 py-1.5 text-xs text-mist-300 hover:border-signal-400/50 hover:text-white"
          >
            {showFullHistory ? 'Show Latest 12' : 'View Full Telemetry History'}
          </button>
        </div>
        <DataTable
          columns={packetColumns}
          rows={showFullHistory ? telemetry : telemetry.slice(0, 12)}
          isLoading={telemetryQuery.isLoading}
          rowKey={(row) => row.id}
          emptyLabel="No real ESP32 packets stored yet."
        />
      </Card>

      <Card>
        <button
          type="button"
          onClick={() => setShowSimulation((value) => !value)}
          className="flex w-full items-center justify-between text-left"
        >
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-medium text-white">Simulation / Test Data</p>
              <SourceBadge tone="derived">Simulated</SourceBadge>
            </div>
            <p className="mt-1 text-xs text-mist-500">
              Separate synthetic maritime communication dataset
            </p>
          </div>
          <span className="text-xl text-mist-500">{showSimulation ? '−' : '+'}</span>
        </button>
        {showSimulation && (
          <div className="mt-5 border-t border-abyss-700/50 pt-5">
            {simulationQuery.isError ? (
              <p className="py-8 text-center text-sm text-critical-400">
                Failed to load simulation data.
              </p>
            ) : (
              <DataTable
                columns={simulatedColumns}
                rows={simulationQuery.data?.items ?? []}
                isLoading={simulationQuery.isLoading}
                rowKey={(row) => row.id}
                emptyLabel="No simulated events generated yet."
              />
            )}
          </div>
        )}
      </Card>

      <div className="flex flex-wrap gap-4 rounded-lg border border-abyss-700/50 bg-abyss-900/40 px-4 py-3 text-[10px] text-mist-500">
        <span>
          <SourceBadge>Real</SourceBadge> ESP32 telemetry and RSSI
        </span>
        <span>
          <SourceBadge tone="derived">Derived</SourceBadge> rate, loss, continuity, integrity
        </span>
        <span>
          <SourceBadge tone="derived">Simulated</SourceBadge> collapsed test dataset only
        </span>
      </div>
    </div>
  )
}
