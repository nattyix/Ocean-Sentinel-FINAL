import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'
import type { CommTestStatus } from '@/types/hardware'

/** Shared TEST MODE state (single poll, consistent across consumers). */
export function useCommTestStatus() {
  return useQuery({
    queryKey: ['comm-test', 'status'] as const,
    queryFn: () => apiClient.get<CommTestStatus>('/api/v1/hardware/comm-test/status'),
    refetchInterval: 2_000,
  })
}
