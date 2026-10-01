/**
 * Types mirroring backend/app/schemas/hardware.py and navigation.py
 * (Sprint 6 — physical vessel prototype).
 */

import type { MaritimeRisk } from '@/types/fusion'

export const HARDWARE_DEVICE_ID = 'esp32-001'

export type HardwareCommand = 'SAFE' | 'WARNING' | 'CRITICAL'
export type SensorState = 'ok' | 'unavailable' | 'initializing'

export interface Vector3 {
  x: number
  y: number
  z: number
}

export interface SensorHealth {
  mpu6050: SensorState
  magnetometer: SensorState
  magnetometer_model: string
}

export interface TelemetryOut {
  id: number
  deviceId: string
  receivedAt: string
  timestampMs: number
  sequence: number
  firmwareVersion: string
  uptimeS: number
  wifiRssiDbm?: number | null
  accelerometer: Vector3
  gyroscope: Vector3
  magneticField: Vector3
  sensorStatus: SensorHealth
}

export interface TelemetryAck {
  deviceId: string
  status: 'accepted' | 'duplicate' | 'simulated_drop'
  receivedAt: string
}

/** nav_advisory embedded in a command uses the backend's snake_case shape
 * (NavigationAdvisoryIn has no serialization aliases). */
export interface NavigationAdvisoryPayload {
  course_clear: boolean
  hazard_detected: boolean
  message: string
  recommended_heading_deg: number | null
  course_alteration_deg: number | null
  alteration_direction: 'starboard' | 'port' | 'none' | null
  distance_to_hazard_km: number | null
}

export interface CommandOut {
  commandId: number
  deviceId: string
  command: HardwareCommand
  riskTier: MaritimeRisk
  message: string
  source: string
  nav_advisory: NavigationAdvisoryPayload | null
  issuedAt: string
  ackedAt: string | null
}

export interface HardwareStatus {
  deviceId: string
  online: boolean
  lastSeen: string | null
  secondsSinceLastSeen: number | null
  lastTelemetry: TelemetryOut | null
  currentCommand: CommandOut | null
}

export interface NavigationAdvisoryRequest {
  vessel_lat: number
  vessel_lon: number
  vessel_heading_deg: number
  hazard_center_lat: number
  hazard_center_lon: number
  hazard_radius_km: number
  safety_margin: number
  risk_tier?: MaritimeRisk
}

export interface NavigationAdvisoryResult {
  status: 'clear' | 'advisory' | 'critical'
  courseClear: boolean
  hazardDetected: boolean
  distanceToHazardKm: number
  bearingToHazardDeg: number
  message: string
  recommendedHeadingDeg: number | null
  courseAlterationDeg: number | null
  alterationDirection: 'starboard' | 'port' | 'none' | null
  riskTier: MaritimeRisk | null
}

export interface PacketLossStats {
  deviceId: string
  windowS: number
  packetsSent: number
  packetsReceived: number
  packetsLost: number
  packetLossPct: number
  minSequence: number | null
  maxSequence: number | null
  isConnected: boolean
  lastSeen: string | null
}

export interface PacketLossHistoryPoint {
  timestamp: string
  packetLossPct: number
  packetsSent: number
  packetsReceived: number
  packetsLost: number
}

/** State of the communication-loss simulation (TEST MODE).
 *  Mirrors backend CommTestStatus — when active, telemetry is suppressed at
 *  the backend ingestion boundary so the real loss pipeline reacts. */
export interface CommTestStatus {
  active: boolean
  deviceId: string | null
  startedAt: string | null
  droppedPackets: number
  lastDroppedSequence: number | null
}
