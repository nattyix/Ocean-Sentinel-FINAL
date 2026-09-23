import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { apiClient } from '@/lib/apiClient'
import type { Page, WaveMeasurement } from '@/types/dataset'

const columns: DataTableColumn<WaveMeasurement>[] = [
  { header: 'Timestamp', accessor: (r) => new Date(r.timestamp).toISOString() },
  { header: 'Station', accessor: (r) => r.station_id },
  { header: 'Wave Ht (m)', accessor: (r) => r.wave_height_m ?? '—', align: 'right' },
  { header: 'Period (s)', accessor: (r) => r.dominant_wave_period_s ?? '—', align: 'right' },
  { header: 'Wind (m/s)', accessor: (r) => r.wind_speed_mps ?? '—', align: 'right' },
  { header: 'Pressure (hPa)', accessor: (r) => r.atmospheric_pressure_hpa ?? '—', align: 'right' },
  { header: 'Source', accessor: (r) => (r.is_fixture ? `${r.source} (fixture)` : r.source) },
]

/** Sprint 2 dataset-inspection page — verifies the wave ingestion pipeline, not final UI polish. */
export function WaveDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['wave-measurements'],
    queryFn: () => apiClient.get<Page<WaveMeasurement>>('/api/v1/wave', { pageSize: 50 }),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Wave Dashboard</h1>
        <p className="text-sm text-mist-500">Raw NOAA NDBC buoy readings (or fixture data)</p>
      </div>

      <Card>
        {isError ? (
          <p className="py-10 text-center text-sm text-critical-400">Failed to load wave data.</p>
        ) : (
          <DataTable
            columns={columns}
            rows={data?.items ?? []}
            isLoading={isLoading}
            rowKey={(r) => r.id}
            emptyLabel="No wave measurements ingested yet."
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
