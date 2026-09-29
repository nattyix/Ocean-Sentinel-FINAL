export type SentinelEventType =
  | 'TELEMETRY'
  | 'SENSOR'
  | 'COMMUNICATION'
  | 'AI_DETECTION'
  | 'FUSION'
  | 'COMMAND'
  | 'ACKNOWLEDGEMENT'
  | 'SYSTEM'
  | 'ERROR'

export type SentinelSeverity = 'INFO' | 'WARNING' | 'CRITICAL' | 'ERROR'
export type SentinelProvenance = 'REAL' | 'DERIVED' | 'SIMULATED'

export interface SentinelLogEvent {
  id: string
  timestamp: string
  eventType: SentinelEventType
  severity: SentinelSeverity
  provenance: SentinelProvenance
  title: string
  description: string
  source: string
  deviceId: string | null
  status: string | null
  relationshipId: string | null
  metadata: Record<string, unknown>
}

export interface SentinelLogResponse {
  items: SentinelLogEvent[]
  summary: {
    events: number
    critical: number
    warnings: number
    aiDetections: number
    commands: number
  }
  generatedAt: string
  hasMore: boolean
  devices: string[]
  sources: string[]
}
