import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { MetricCard } from '@/components/ui/MetricCard'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { apiClient } from '@/lib/apiClient'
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
  const statusQuery = useQuery({
    queryKey: ['datasets-status'],
    queryFn: () => apiClient.get<DatasetsStatus>('/api/v1/datasets/status'),
  })

  const qualityQuery = useQuery({
    queryKey: ['data-health'],
    queryFn: () => apiClient.get<DataQualityReport[]>('/api/v1/health/data'),
  })

  const status = statusQuery.data

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Data Quality Dashboard</h1>
        <p className="text-sm text-mist-500">
          Row counts, freshness, and validation across all pillars
        </p>
      </div>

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
