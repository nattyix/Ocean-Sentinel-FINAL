import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { MetricCard } from '@/components/ui/MetricCard'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { apiClient } from '@/lib/apiClient'
import { SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import type { DataQualityReport, DatasetsStatus } from '@/types/dataset'

function SummaryRow({ label, summary }: { label: string; summary: DatasetsStatus['wave'] }) {
  return (
    <div className="flex items-center justify-between border-b border-abyss-700/40 py-2 text-sm">
      <span className="text-mist-300">{label}</span>
      <div className="flex gap-6 text-xs text-mist-500">
        <span>{summary.rowCount} rows</span>
        <span>{summary.fixtureRowCount} fixture</span>
        <span>{summary.stationCount} stations</span>
      </div>
    </div>
  )
}

/** Sprint 2 dataset-inspection page — dataset freshness + validation status across all pillars. */
export function DataQualityDashboardPage() {
  const { statusQuery: hardwareStatusQuery, telemetryQuery, packetQuery } = useHardwareInspection()
  const statusQuery = useQuery({
    queryKey: ['datasets-status'],
    queryFn: () => apiClient.get<DatasetsStatus>('/api/v1/datasets/status'),
  })

  const qualityQuery = useQuery({
    queryKey: ['data-health'],
    queryFn: () => apiClient.get<DataQualityReport[]>('/api/v1/health/data'),
  })

  const status = statusQuery.data
  const hardware = hardwareStatusQuery.data
  const telemetry = telemetryQuery.data ?? []
  const packet = packetQuery.data
  const latest = telemetry[0]
  const enoughHistory = (packet?.packetsSent ?? 0) > 1
  const hardwareChecks = [
    {
      label: 'Telemetry freshness',
      known: !!hardware,
      passed: hardware?.online ?? false,
      detail:
        hardware?.secondsSinceLastSeen != null
          ? `${hardware.secondsSinceLastSeen.toFixed(1)}s old`
          : 'No telemetry',
    },
    {
      label: 'MPU6050 communication',
      known: !!latest,
      passed: latest?.sensorStatus.mpu6050 === 'ok',
      detail: latest?.sensorStatus.mpu6050 ?? 'Unknown',
    },
    {
      label: 'QMC5883L communication',
      known: !!latest,
      passed: latest?.sensorStatus.magnetometer === 'ok',
      detail: latest?.sensorStatus.magnetometer ?? 'Unknown',
    },
    {
      label: 'Sequence integrity',
      known: enoughHistory,
      passed: enoughHistory && (packet?.packetsLost ?? 0) === 0,
      detail: enoughHistory
        ? `${packet?.packetsLost ?? 0} inferred lost`
        : 'Insufficient telemetry history',
    },
    {
      label: 'Sample completeness',
      known: telemetry.length > 0,
      passed:
        telemetry.length > 0 &&
        telemetry.every(
          (row) =>
            Object.values(row.accelerometer).every(Number.isFinite) &&
            Object.values(row.gyroscope).every(Number.isFinite) &&
            Object.values(row.magneticField).every(Number.isFinite),
        ),
      detail: telemetry.length > 0 ? `${telemetry.length} validated samples` : 'No samples',
    },
  ]
  const knownChecks = hardwareChecks.filter((check) => check.known)
  const overallHardwareQuality =
    knownChecks.length === 0
      ? 'UNKNOWN'
      : knownChecks.every((check) => check.passed)
        ? 'PASSING'
        : 'ATTENTION'

  return (
    <div className="flex flex-col gap-6">
      <header className="relative overflow-hidden rounded-xl border border-signal-400/20 bg-gradient-to-br from-abyss-800 via-abyss-900 to-abyss-950 p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.3em] text-signal-400">
              System Integrity
            </p>
            <h1 className="text-2xl font-semibold text-white">Data Quality Observatory</h1>
            <p className="mt-1 text-sm text-mist-400">
              Explainable health checks across physical telemetry and datasets
            </p>
          </div>
          <div
            className={`rounded-full border px-3 py-1.5 text-[10px] font-bold tracking-widest ${overallHardwareQuality === 'PASSING' ? 'border-signal-400/30 bg-signal-400/10 text-signal-400' : 'border-warning-400/30 bg-warning-400/10 text-warning-400'}`}
          >
            {overallHardwareQuality}
          </div>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded border border-abyss-600/50 bg-abyss-950/40 p-3">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Checks supported</p>
            <p className="mt-1 font-mono text-xl text-white">{knownChecks.length}</p>
          </div>
          <div className="rounded border border-abyss-600/50 bg-abyss-950/40 p-3">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Checks passing</p>
            <p className="mt-1 font-mono text-xl text-signal-400">
              {knownChecks.filter((check) => check.passed).length}
            </p>
          </div>
          <div className="rounded border border-abyss-600/50 bg-abyss-950/40 p-3">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Physical samples</p>
            <p className="mt-1 font-mono text-xl text-white">{telemetry.length}</p>
          </div>
        </div>
      </header>

      <Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-white">Physical Telemetry Quality</p>
            <p className="text-xs text-mist-500">
              Calculated from stored ESP32 packets; no manufactured quality score
            </p>
          </div>
          <SourceBadge>{overallHardwareQuality}</SourceBadge>
        </div>
        <div className="flex flex-col gap-2">
          {hardwareChecks.map((check) => (
            <div
              key={check.label}
              className="flex flex-wrap items-center justify-between gap-2 border-b border-abyss-700/40 py-2 text-xs"
            >
              <span className="text-mist-300">{check.label}</span>
              <span className="flex items-center gap-2 text-mist-500">
                {check.detail}
                <StatusBadge
                  passed={check.known && check.passed}
                  label={!check.known ? 'unknown' : check.passed ? 'ok' : 'attention'}
                />
              </span>
            </div>
          ))}
        </div>
        <p className="mt-3 text-[10px] text-mist-600">
          Duplicate request counts and calibration accuracy cannot be reconstructed from persisted
          telemetry and are reported as unavailable rather than assumed.
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Wave Rows" value={status?.wave.rowCount ?? '—'} />
        <MetricCard label="Geomagnetic Rows" value={status?.geomagnetic.rowCount ?? '—'} />
        <MetricCard label="Communication Rows" value={status?.communication.rowCount ?? '—'} />
        <MetricCard label="Image Rows" value={status?.images.rowCount ?? '—'} />
      </div>

      <Card>
        <p className="mb-2 text-sm font-medium text-white">Dataset Summary</p>
        {status ? (
          <div>
            <SummaryRow label="Wave" summary={status.wave} />
            <SummaryRow label="Geomagnetic" summary={status.geomagnetic} />
            <SummaryRow label="Communication" summary={status.communication} />
            <SummaryRow label="Images" summary={status.images} />
          </div>
        ) : (
          <p className="py-6 text-center text-sm text-mist-500">Loading dataset summary…</p>
        )}
      </Card>

      <Card>
        <p className="mb-3 text-sm font-medium text-white">Validation Checks</p>
        {qualityQuery.data ? (
          <div className="flex flex-col gap-4">
            {qualityQuery.data.map((report) => (
              <div key={report.pillar}>
                <div className="mb-1.5 flex items-center gap-2">
                  <span className="text-sm font-medium capitalize text-mist-300">
                    {report.pillar}
                  </span>
                  <StatusBadge
                    passed={report.allPassed}
                    label={report.allPassed ? 'passing' : 'failing'}
                  />
                </div>
                <ul className="flex flex-col gap-1 pl-1">
                  {report.checks.map((check) => (
                    <li
                      key={check.checkName}
                      className="flex items-center justify-between text-xs text-mist-500"
                    >
                      <span>{check.checkName}</span>
                      <span className="flex items-center gap-2">
                        {check.detail}
                        <StatusBadge passed={check.passed} label={check.passed ? 'ok' : 'fail'} />
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        ) : (
          <p className="py-6 text-center text-sm text-mist-500">Loading validation checks…</p>
        )}
      </Card>
    </div>
  )
}
