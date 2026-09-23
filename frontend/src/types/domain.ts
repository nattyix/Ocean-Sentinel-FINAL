/**
 * Shared domain types for Ocean Sentinel entities.
 * Mirrors the backend Pydantic schemas (see backend/app/schemas).
 * No business logic here — types only.
 */

export type PillarName = 'wave' | 'geomagnetic' | 'comm' | 'seastate'

export interface PillarScore {
  pillar: PillarName
  score: number
  timestamp: string
}

export interface Station {
  id: string
  stationCode: string
  name: string
  lat: number
  lon: number
  riskIndex: number
  lastSeen: string
}

export interface AlertItem {
  id: string
  stationId: string
  triggeredAt: string
  riskTier: 'nominal' | 'warning' | 'critical'
  riskIndex: number
  summary: string
  acknowledged: boolean
}

export interface SystemStatus {
  status: 'operational' | 'degraded' | 'offline'
  apiVersion: string
  timestamp: string
}
