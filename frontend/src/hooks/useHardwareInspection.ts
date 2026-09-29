import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'
import {
  HARDWARE_DEVICE_ID,
  type HardwareStatus,
  type PacketLossHistoryPoint,
  type PacketLossStats,
  type TelemetryOut,
} from '@/types/hardware'

export function useHardwareInspection() {
  const statusQuery = useQuery({
    queryKey: ['hardware', 'status'],
    queryFn: () =>
      apiClient.get<HardwareStatus>('/api/v1/hardware/status', {
        device_id: HARDWARE_DEVICE_ID,
      }),
    refetchInterval: 2_000,
  })
  const telemetryQuery = useQuery({
    queryKey: ['hardware', 'telemetry', 120],
    queryFn: () =>
      apiClient.get<TelemetryOut[]>('/api/v1/hardware/telemetry', {
        device_id: HARDWARE_DEVICE_ID,
        limit: 120,
      }),
    refetchInterval: 4_000,
  })
  const packetQuery = useQuery({
    queryKey: ['packet-loss', HARDWARE_DEVICE_ID],
    queryFn: () =>
      apiClient.get<PacketLossStats>('/api/v1/hardware/packet-loss', {
        device_id: HARDWARE_DEVICE_ID,
        window: 60,
      }),
    refetchInterval: 2_000,
  })
  const packetHistoryQuery = useQuery({
    queryKey: ['packet-loss-history', HARDWARE_DEVICE_ID, 300, 10],
    queryFn: () =>
      apiClient.get<PacketLossHistoryPoint[]>('/api/v1/hardware/packet-loss/history', {
        device_id: HARDWARE_DEVICE_ID,
        window: 300,
        bucket: 10,
      }),
    refetchInterval: 5_000,
  })

  return { statusQuery, telemetryQuery, packetQuery, packetHistoryQuery }
}
