import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { apiClient } from '@/lib/apiClient'
import type { CommunicationEvent, Page } from '@/types/dataset'

const columns: DataTableColumn<CommunicationEvent>[] = [
  { header: 'Timestamp', accessor: (r) => new Date(r.timestamp).toISOString() },
  { header: 'Station', accessor: (r) => r.station_id },
  { header: 'Latency (ms)', accessor: (r) => r.latency_ms.toFixed(0), align: 'right' },
  { header: 'Packet Loss (%)', accessor: (r) => r.packet_loss_pct.toFixed(1), align: 'right' },
  { header: 'Signal (dBm)', accessor: (r) => r.signal_strength_dbm.toFixed(1), align: 'right' },
  {
    header: 'Link',
    accessor: (r) => (
      <StatusBadge passed={r.satellite_link_up} label={r.satellite_link_up ? 'up' : 'down'} />
    ),
  },
  { header: 'Anomaly', accessor: (r) => r.injected_anomaly_type ?? '—' },
]

/** Sprint 2 dataset-inspection page — every row here is simulated data, never real comm traffic. */
export function CommunicationDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['communication-events'],
    queryFn: () =>
      apiClient.get<Page<CommunicationEvent>>('/api/v1/communication', { pageSize: 50 }),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Communication Dashboard</h1>
        <p className="text-sm text-mist-500">
          Simulated maritime communication events — no real comm traffic dataset exists publicly
        </p>
      </div>

      <Card>
        {isError ? (
          <p className="py-10 text-center text-sm text-critical-400">
            Failed to load communication data.
          </p>
        ) : (
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            isLoading={isLoading}
            rowKey={(r) => r.id}
            emptyLabel="No communication events generated yet."
          />
        )}
      </Card>

      {data && (
        <p className="text-xs text-mist-500">
          Showing {data.items.length} of {data.total} total events.
        </p>
      )}
    </div>
  )
}
