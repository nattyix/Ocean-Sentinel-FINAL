import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { Reading, SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { Sparkline } from '@/components/ui/Sparkline'
import { HMC5883LCompass } from '@/components/hardware/HMC5883LCompass'
import { TelemetryTimeline } from '@/components/hardware/TelemetryTimeline'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { headingFromField } from '@/lib/attitude'
import { vectorMagnitude } from '@/lib/hardwareMetrics'
import { apiClient } from '@/lib/apiClient'
import type { GeomagneticMeasurement, Page } from '@/types/dataset'
import type { TelemetryOut } from '@/types/hardware'

const columns: DataTableColumn<GeomagneticMeasurement>[] = [
  { header: 'Timestamp', accessor: (r) => new Date(r.timestamp).toISOString() },
  { header: 'Station', accessor: (r) => r.station_id },
  { header: 'Lat', accessor: (r) => r.latitude.toFixed(2), align: 'right' },
  { header: 'Lon', accessor: (r) => r.longitude.toFixed(2), align: 'right' },
  { header: 'Intensity (nT)', accessor: (r) => r.magnetic_intensity_nt.toFixed(1), align: 'right' },
  { header: 'Anomaly (nT)', accessor: (r) => r.magnetic_anomaly_nt.toFixed(1), align: 'right' },
  { header: 'Kp', accessor: (r) => r.kp_index ?? '—', align: 'right' },
  { header: 'Source', accessor: (r) => (r.is_fixture ? `${r.source} (fixture)` : r.source) },
]

const magneticColumns: DataTableColumn<TelemetryOut>[] = [
  { header: 'Received', accessor: (r) => new Date(r.receivedAt).toLocaleTimeString() },
  { header: 'Sequence', accessor: (r) => r.sequence, align: 'right' },
  { header: 'Field X (µT)', accessor: (r) => r.magneticField.x.toFixed(1), align: 'right' },
  { header: 'Field Y (µT)', accessor: (r) => r.magneticField.y.toFixed(1), align: 'right' },
  { header: 'Field Z (µT)', accessor: (r) => r.magneticField.z.toFixed(1), align: 'right' },
  {
    header: '|B| (µT)',
    accessor: (r) => vectorMagnitude(r.magneticField).toFixed(1),
    align: 'right',
  },
]

/** Sprint 2 dataset-inspection page — verifies the EMAG2 geomagnetic ingestion pipeline. */
export function GeomagneticDashboardPage() {
  const { statusQuery, telemetryQuery } = useHardwareInspection()
  const { data, isLoading, isError } = useQuery({
    queryKey: ['geomagnetic-measurements'],
    queryFn: () =>
      apiClient.get<Page<GeomagneticMeasurement>>('/api/v1/geomagnetic', { pageSize: 50 }),
  })
  const latest = telemetryQuery.data?.[0]
  const magnitudeHistory = [...(telemetryQuery.data ?? [])]
    .reverse()
    .map((row) => vectorMagnitude(row.magneticField))
  const chronological = [...(telemetryQuery.data ?? [])].reverse()

  return (
    <div className="flex flex-col gap-6">
      <header className="relative overflow-hidden rounded-xl border border-signal-400/20 bg-gradient-to-br from-abyss-800 via-abyss-900 to-abyss-950 p-5 sm:p-7">
        <div className="absolute right-0 top-0 h-40 w-40 rounded-full bg-signal-400/5 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.3em] text-signal-400">
              Sensor Intelligence
            </p>
            <h1 className="text-2xl font-semibold text-white">Local Magnetic Field</h1>
            <p className="mt-1 text-sm text-mist-400">
              ESP32-001 / QMC5883L / navigation observation
            </p>
          </div>
          <div
            className={`flex items-center gap-2 rounded-full border px-3 py-1.5 ${statusQuery.data?.online ? 'border-signal-400/30 bg-signal-400/10 text-signal-400' : 'border-critical-400/30 bg-critical-400/10 text-critical-400'}`}
          >
            <span
              className={`h-2 w-2 rounded-full ${statusQuery.data?.online ? 'animate-pulse bg-signal-400' : 'bg-critical-400'}`}
            />
            <span className="text-[10px] font-bold tracking-widest">
              {statusQuery.data?.online ? 'LIVE' : 'OFFLINE'}
            </span>
          </div>
        </div>
      </header>

      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-white">Local Magnetic Field</p>
            <p className="text-xs text-mist-500">
              ESP32-001 · QMC5883L · uncalibrated local measurement
            </p>
          </div>
          <SourceBadge>Real sensor data</SourceBadge>
        </div>
        {latest ? (
          <>
            <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
              <HMC5883LCompass magneticField={latest.magneticField} />
              <div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Reading
                    label="Field X"
                    value={latest.magneticField.x.toFixed(1)}
                    unit="µT · real"
                  />
                  <Reading
                    label="Field Y"
                    value={latest.magneticField.y.toFixed(1)}
                    unit="µT · real"
                  />
                  <Reading
                    label="Field Z"
                    value={latest.magneticField.z.toFixed(1)}
                    unit="µT · real"
                  />
                  <Reading
                    label="Total field"
                    value={vectorMagnitude(latest.magneticField).toFixed(1)}
                    unit="µT · derived"
                  />
                  <Reading
                    label="Heading"
                    value={(headingFromField(latest.magneticField) ?? 0).toFixed(0)}
                    unit="° · derived, uncalibrated"
                  />
                  <Reading label="Calibration" value="Unavailable" unit="not calculated" />
                </div>
                <div className="mt-4 rounded border border-abyss-700/50 bg-abyss-900/50 p-3 text-xs">
                  <div className="flex justify-between py-1">
                    <span className="text-mist-500">Sensor model</span>
                    <span className="font-mono text-white">
                      {latest.sensorStatus.magnetometer_model}
                    </span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-mist-500">Sensor health</span>
                    <span className="font-mono text-signal-400">
                      {latest.sensorStatus.magnetometer.toUpperCase()}
                    </span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-mist-500">Last sample</span>
                    <span className="font-mono text-white">
                      {new Date(latest.receivedAt).toLocaleTimeString()}
                    </span>
                  </div>
                </div>
              </div>
            </div>
            <div className="mt-4">
              <p className="mb-2 text-xs text-mist-500">Local field magnitude history</p>
              <Sparkline values={magnitudeHistory} color="var(--color-signal-400)" />
            </div>
            <p className="mt-3 text-[10px] text-mist-500">
              Latest {new Date(latest.receivedAt).toLocaleString()} ·{' '}
              {latest.sensorStatus.magnetometer_model} {latest.sensorStatus.magnetometer} ·{' '}
              {telemetryQuery.data?.length ?? 0} recent samples · device{' '}
              {statusQuery.data?.online ? 'online' : 'offline'}
            </p>
          </>
        ) : (
          <p className="py-8 text-center text-sm text-mist-500">
            No physical magnetometer telemetry available.
          </p>
        )}
        <div className="mt-4 rounded border border-warning-500/20 bg-warning-500/5 p-3 text-xs text-warning-300">
          This local magnetometer does not measure global Kp or directly detect geomagnetic storms.
        </div>
      </Card>

      <Card>
        <div className="mb-4 flex items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-white">Magnetic Field Timeline</p>
            <p className="text-xs text-mist-500">
              Real X/Y/Z measurements from stored QMC5883L samples
            </p>
          </div>
          <SourceBadge>Real</SourceBadge>
        </div>
        <TelemetryTimeline
          series={[
            {
              label: 'Field X',
              color: '#5eead4',
              values: chronological.map((row) => row.magneticField.x),
            },
            {
              label: 'Field Y',
              color: '#fbbf24',
              values: chronological.map((row) => row.magneticField.y),
            },
            {
              label: 'Field Z',
              color: '#f87171',
              values: chronological.map((row) => row.magneticField.z),
            },
          ]}
        />
      </Card>

      <Card>
        <p className="mb-3 text-sm font-medium text-white">Recent QMC5883L History</p>
        <DataTable
          columns={magneticColumns}
          rows={(telemetryQuery.data ?? []).slice(0, 20)}
          isLoading={telemetryQuery.isLoading}
          rowKey={(r) => r.id}
          emptyLabel="No magnetometer telemetry stored yet."
        />
      </Card>

      <Card>
        <div className="mb-3 flex items-center gap-2">
          <p className="text-sm font-medium text-white">External Geomagnetic Dataset</p>
          <SourceBadge tone="derived">Separate source</SourceBadge>
        </div>
        {isError ? (
          <p className="py-10 text-center text-sm text-critical-400">
            Failed to load geomagnetic data.
          </p>
        ) : (
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            isLoading={isLoading}
            rowKey={(r) => r.id}
            emptyLabel="No geomagnetic measurements ingested yet."
          />
        )}
      </Card>

      {data && (
        <p className="text-xs text-mist-500">
          Showing {data.items.length} of {data.total} total measurements.
        </p>
      )}
    </div>
  )
}
