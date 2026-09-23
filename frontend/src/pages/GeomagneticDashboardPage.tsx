import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { DataTable, type DataTableColumn } from '@/components/ui/DataTable'
import { apiClient } from '@/lib/apiClient'
import type { GeomagneticMeasurement, Page } from '@/types/dataset'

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

/** Sprint 2 dataset-inspection page — verifies the EMAG2 geomagnetic ingestion pipeline. */
export function GeomagneticDashboardPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['geomagnetic-measurements'],
    queryFn: () =>
      apiClient.get<Page<GeomagneticMeasurement>>('/api/v1/geomagnetic', { pageSize: 50 }),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Geomagnetic Dashboard</h1>
        <p className="text-sm text-mist-500">EMAG2 grid readings normalized to nanotesla</p>
      </div>

      <Card>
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
