/**
 * Static scene data for Mission Control: simulated vessel routes and buoy
 * positions. Buoy coordinates match the real Monterey Bay area already used
 * throughout the project (Sprint 2 fixtures, station 46042) — vessels are
 * explicitly simulated per the Sprint 5 brief ("Display simulated vessels"),
 * looping along a fixed set of waypoints rather than following any real AIS
 * feed (no such feed exists in this project — see SDD's real-vs-simulated
 * principle, applied consistently here too).
 */

import type { BuoyStation, SimulatedVessel } from '@/types/missionControl'

export const BUOY_STATIONS: BuoyStation[] = [
  { id: 'buoy-46042', name: 'Monterey Bay (46042)', position: { lat: 36.785, lon: -122.398 } },
  { id: 'buoy-north', name: 'North Relay', position: { lat: 37.05, lon: -122.55 } },
  { id: 'buoy-south', name: 'South Relay', position: { lat: 36.5, lon: -122.1 } },
  { id: 'buoy-east', name: 'Coastal Shelf', position: { lat: 36.7, lon: -121.95 } },
]

export const SIMULATED_VESSELS: SimulatedVessel[] = [
  {
    id: 'vessel-1',
    name: 'MV Kestrel',
    destination: 'Port of Oakland',
    speedKnots: 14,
    commHealth: 0.92,
    route: [
      { lat: 36.4, lon: -122.6 },
      { lat: 36.7, lon: -122.35 },
      { lat: 37.0, lon: -122.1 },
      { lat: 37.3, lon: -121.9 },
    ],
  },
  {
    id: 'vessel-2',
    name: 'MV Tradewind',
    destination: 'Port of Long Beach',
    speedKnots: 11,
    commHealth: 0.78,
    route: [
      { lat: 37.2, lon: -122.7 },
      { lat: 36.8, lon: -122.5 },
      { lat: 36.3, lon: -122.2 },
      { lat: 35.9, lon: -121.8 },
    ],
  },
  {
    id: 'vessel-3',
    name: 'MV Horizon Star',
    destination: 'Port of San Francisco',
    speedKnots: 9,
    commHealth: 0.65,
    route: [
      { lat: 36.55, lon: -121.85 },
      { lat: 36.8, lon: -122.15 },
      { lat: 37.05, lon: -122.4 },
    ],
  },
]

/** Interpolates a vessel's position at fraction `t` (0-1) along its looping route. */
export function positionAlongRoute(
  route: SimulatedVessel['route'],
  t: number,
): { lat: number; lon: number; headingDeg: number } {
  const n = route.length
  const scaled = ((t % 1) + 1) % 1 // normalize into [0, 1)
  const segmentLength = 1 / n
  const segmentIndex = Math.floor(scaled / segmentLength)
  const segmentT = (scaled - segmentIndex * segmentLength) / segmentLength

  const from = route[segmentIndex]
  const to = route[(segmentIndex + 1) % n]

  if (!from || !to) {
    // route is always non-empty by construction (see SIMULATED_VESSELS) — this
    // branch only exists to satisfy strict noUncheckedIndexedAccess typing.
    return { lat: 0, lon: 0, headingDeg: 0 }
  }

  const lat = from.lat + (to.lat - from.lat) * segmentT
  const lon = from.lon + (to.lon - from.lon) * segmentT
  const headingDeg = (Math.atan2(to.lon - from.lon, to.lat - from.lat) * 180) / Math.PI

  return { lat, lon, headingDeg }
}
