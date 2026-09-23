/** Types for the Sprint 5 Mission Control map. */

import type { MaritimeRisk } from '@/types/fusion'

export interface LatLon {
  lat: number
  lon: number
}

export interface SimulatedVessel {
  id: string
  name: string
  route: LatLon[] // waypoints the vessel loops through
  speedKnots: number
  destination: string
  commHealth: number // 0-1, drives marker color independent of the route animation
}

export interface BuoyStation {
  id: string
  name: string
  position: LatLon
}

export type LayerId = 'wave' | 'geomagnetic' | 'communication' | 'aiRisk'

export interface LayerToggleState {
  wave: boolean
  geomagnetic: boolean
  communication: boolean
  aiRisk: boolean
}

export const RISK_TIER_COLOR: Record<MaritimeRisk, string> = {
  SAFE: '#5eead4',
  LOW: '#1fe1c4',
  MODERATE: '#fbbf24',
  HIGH: '#d97706',
  CRITICAL: '#ef4444',
}
