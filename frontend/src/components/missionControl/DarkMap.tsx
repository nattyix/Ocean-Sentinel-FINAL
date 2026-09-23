import 'leaflet/dist/leaflet.css'
import { Fragment, useEffect, useRef, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Circle, Tooltip, useMap } from 'react-leaflet'
import { BUOY_STATIONS, SIMULATED_VESSELS, positionAlongRoute } from '@/lib/oceanScene'
import { RISK_TIER_COLOR } from '@/types/missionControl'
import type { LayerToggleState } from '@/types/missionControl'
import type { MaritimeRisk } from '@/types/fusion'

// CARTO's dark basemap — free, no API key/signup required (unlike Mapbox),
// matching the "reliability first" priority for a demo this week.
const DARK_TILE_URL = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
const CENTER: [number, number] = [36.8, -122.2]

interface DarkMapProps {
  layers: LayerToggleState
  riskTier: MaritimeRisk
  riskScore: number
  overallRiskTier: MaritimeRisk // drives vessel status escalation, independent of the timeline scrub
  selectedVesselId: string | null
  onSelectVessel: (id: string | null) => void
}

/** Keeps the animation loop running via requestAnimationFrame without re-mounting the map. */
function useAnimationClock(running: boolean): number {
  const [t, setT] = useState(0)
  const frameRef = useRef<number>(0)
  const startRef = useRef<number | null>(null)

  useEffect(() => {
    if (!running) return
    startRef.current = performance.now() - t * 60_000

    function tick(now: number): void {
      const start = startRef.current ?? now
      const elapsedMinutes = (now - start) / 60_000
      setT(elapsedMinutes / 4) // one full route loop every ~4 simulated minutes
      frameRef.current = requestAnimationFrame(tick)
    }
    frameRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frameRef.current)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- intentionally not depending on `t`
  }, [running])

  return t
}

function MapReadyFocus(): null {
  const map = useMap()
  useEffect(() => {
    map.setView(CENTER, 8)
  }, [map])
  return null
}

/** Vessel status color: real simulated comm health, escalated one tier if the
 * overall fused risk is HIGH/CRITICAL — a documented heuristic (vessels don't
 * have their own trained risk model; this derives a plausible per-vessel
 * indicator from data the app genuinely has), not a separate AI prediction. */
function vesselStatusColor(commHealth: number, overallRiskTier: MaritimeRisk): string {
  const escalated = overallRiskTier === 'HIGH' || overallRiskTier === 'CRITICAL'
  if (commHealth < 0.5 || (escalated && commHealth < 0.7)) return '#ef4444' // critical
  if (commHealth < 0.75 || escalated) return '#fbbf24' // warning
  return '#5eead4' // safe
}

export function DarkMap({
  layers,
  riskTier,
  riskScore,
  overallRiskTier,
  selectedVesselId,
  onSelectVessel,
}: DarkMapProps) {
  const t = useAnimationClock(true)
  const riskColor = RISK_TIER_COLOR[riskTier]
  const isElevated = riskTier === 'HIGH' || riskTier === 'CRITICAL'

  // Slow ~3.5s breathing cycle, more pronounced when risk is elevated —
  // per demo feedback, the static circle read as "flat" rather than "alive".
  const breath = Math.sin(t * (isElevated ? 9 : 4))

  return (
    <MapContainer
      center={CENTER}
      zoom={8}
      className="h-full w-full"
      style={{ background: '#050b14' }}
      zoomControl={true}
    >
      <MapReadyFocus />
      <TileLayer
        url={DARK_TILE_URL}
        attribution='&copy; <a href="https://carto.com/">CARTO</a> &copy; OpenStreetMap contributors'
      />

      {layers.aiRisk && (
        <Circle
          center={CENTER}
          radius={60_000 + riskScore * 40_000 + (isElevated ? breath * 4_000 : 0)}
          pathOptions={{
            color: riskColor,
            fillColor: riskColor,
            fillOpacity: isElevated ? 0.16 + 0.1 * breath : 0.12,
            weight: 2,
            opacity: isElevated ? 0.65 + 0.25 * breath : 0.5,
          }}
        />
      )}

      {(layers.wave || layers.geomagnetic || layers.communication) &&
        BUOY_STATIONS.map((buoy, i) => {
          // Radar-pulse ring: a second, larger circle whose radius/opacity
          // cycles outward from each buoy, sweeping ~3s out of phase per
          // station so they don't all pulse in lockstep.
          const pulsePhase = (t * 1.2 + i * 0.3) % 1
          return (
            <Fragment key={buoy.id}>
              <Circle
                center={[buoy.position.lat, buoy.position.lon]}
                radius={2_000 + pulsePhase * 9_000}
                pathOptions={{
                  color: '#1fe1c4',
                  fillColor: 'transparent',
                  weight: 1.5,
                  opacity: Math.max(0, 0.5 - pulsePhase * 0.5),
                }}
              />
              <CircleMarker
                center={[buoy.position.lat, buoy.position.lon]}
                radius={6}
                pathOptions={{
                  color: '#1fe1c4',
                  fillColor: '#1fe1c4',
                  fillOpacity: 0.6 + 0.25 * Math.sin(t * 20 + buoy.id.length),
                  weight: 2,
                }}
              >
                <Tooltip direction="top" offset={[0, -6]}>
                  {buoy.name}
                </Tooltip>
              </CircleMarker>
            </Fragment>
          )
        })}

      {SIMULATED_VESSELS.map((vessel) => {
        const { lat, lon } = positionAlongRoute(vessel.route, t + vessel.id.length * 0.15)
        const isSelected = selectedVesselId === vessel.id
        const color = vesselStatusColor(vessel.commHealth, overallRiskTier)

        return (
          <CircleMarker
            key={vessel.id}
            center={[lat, lon]}
            radius={isSelected ? 9 : 7}
            pathOptions={{
              color,
              fillColor: color,
              fillOpacity: 0.9,
              weight: isSelected ? 3 : 2,
            }}
            eventHandlers={{
              click: () => onSelectVessel(isSelected ? null : vessel.id),
            }}
          >
            <Tooltip direction="top" offset={[0, -8]}>
              {vessel.name} → {vessel.destination}
            </Tooltip>
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}
