import { Suspense, useRef, useMemo } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import { OceanShader } from './OceanShader'
import { VesselModel } from './VesselModel'
import { HazardVisualization } from './HazardVisualization'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'
import { useSim } from './SimContext'

interface OceanEnvironmentProps {
  headingDeg: number | null
  rollDeg: number | null
  pitchDeg: number | null
  online: boolean
  telemetryFresh: boolean
  dataMode?: 'hardware' | 'simulation'
}

function degToRad(deg: number): number {
  return (deg * Math.PI) / 180
}

function SkyDome() {
  const material = useMemo(() => {
    const mat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {},
      vertexShader: `
        varying vec3 vPos;
        void main(){
          vPos = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        varying vec3 vPos;
        void main(){
          float h = normalize(vPos).y;
          vec3 skyTop = vec3(0.35, 0.55, 0.82);
          vec3 skyMid = vec3(0.55, 0.72, 0.90);
          vec3 skyHorizon = vec3(0.75, 0.85, 0.95);

          vec3 col = mix(skyHorizon, skyMid, smoothstep(0.0, 0.15, h));
          col = mix(col, skyTop, smoothstep(0.15, 0.6, h));

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    })
    return mat
  }, [])

  return (
    <mesh material={material}>
      <sphereGeometry args={[100, 32, 20]} />
    </mesh>
  )
}

function CameraRig({ headingRad }: { headingRad: number }) {
  const { camera } = useThree()
  const currentAngle = useRef(0)

  useFrame((_, delta) => {
    const lerp = 1 - Math.pow(0.004, delta)
    currentAngle.current += (headingRad - currentAngle.current) * lerp

    const dist = 12.0
    const height = 7.0
    const cx = Math.sin(currentAngle.current) * dist
    const cz = Math.cos(currentAngle.current) * dist

    camera.position.set(cx, height, cz)
    camera.lookAt(0, 0, -8)
  })

  return null
}

function SceneContent({
  headingRad,
  rollRad,
  pitchRad,
  online,
  reducedMotion,
}: {
  headingRad: number
  rollRad: number
  pitchRad: number
  online: boolean
  reducedMotion: boolean
}) {
  return (
    <>
      <color attach="background" args={['#7ab8d8']} />

      <ambientLight intensity={1.0} color="#f0f4ff" />
      <directionalLight
        position={[20, 30, 15]}
        intensity={2.0}
        color="#ffffff"
        castShadow={false}
      />
      <directionalLight position={[-10, 18, -15]} intensity={0.7} color="#b0d0e8" />
      <hemisphereLight args={['#88c8e8', '#1a3a5e', 0.9]} />

      <SkyDome />
      <fog attach="fog" args={['#7ab8d8', 55, 110]} />

      <OceanShader reducedMotion={reducedMotion} />
      <VesselModel headingRad={headingRad} rollRad={rollRad} pitchRad={pitchRad} online={online} />
      <HazardVisualization />
      <CameraRig headingRad={headingRad} />
    </>
  )
}

/* ── HTML Overlays ─────────────────────────────────────────────────── */

function VesselStatusOverlay({
  headingDeg,
  rollDeg,
  pitchDeg,
  telemetryFresh,
}: {
  headingDeg: number | null
  rollDeg: number | null
  pitchDeg: number | null
  telemetryFresh: boolean
}) {
  const h = headingDeg != null ? Math.round(((headingDeg % 360) + 360) % 360) : 0
  const r = rollDeg != null ? rollDeg : 0
  const p = pitchDeg != null ? pitchDeg : 0

  return (
    <div className="absolute left-3 top-3 z-10 rounded-lg border border-white/10 bg-black/50 px-3 py-2 font-mono text-[10px] text-white/90 backdrop-blur-sm">
      <p className="mb-1 text-[9px] font-bold uppercase tracking-widest text-white/60">
        Vessel Status
      </p>
      <div className="grid grid-cols-2 gap-x-4 gap-y-0.5">
        <span className="text-white/50">Heading</span>
        <span className="text-right font-bold text-white">{String(h).padStart(3, '0')}°</span>
        <span className="text-white/50">Roll</span>
        <span className="text-right font-bold text-white">
          {r >= 0 ? '+' : ''}
          {r.toFixed(1)}°
        </span>
        <span className="text-white/50">Pitch</span>
        <span className="text-right font-bold text-white">
          {p >= 0 ? '+' : ''}
          {p.toFixed(1)}°
        </span>
        <span className="text-white/50">Data</span>
        <span
          className={`text-right font-bold ${telemetryFresh ? 'text-signal-400' : 'text-warning-400'}`}
        >
          {telemetryFresh ? 'LIVE' : 'HOLD'}
        </span>
      </div>
    </div>
  )
}

function HeadingIndicator({ headingDeg }: { headingDeg: number | null }) {
  const h = headingDeg != null ? Math.round(((headingDeg % 360) + 360) % 360) : 0

  const markers = useMemo(() => {
    const labels: { deg: number; label: string }[] = [
      { deg: 330, label: '330' },
      { deg: 345, label: '' },
      { deg: 0, label: 'N' },
      { deg: 15, label: '' },
      { deg: 30, label: '030' },
      { deg: 60, label: '060' },
      { deg: 90, label: 'E' },
      { deg: 120, label: '120' },
    ]
    return labels
  }, [])

  return (
    <div className="absolute left-1/2 top-2 z-10 -translate-x-1/2">
      <div className="flex items-center gap-0 rounded-lg border border-white/10 bg-black/50 px-3 py-1.5 font-mono text-[10px] backdrop-blur-sm">
        {markers.map((m, i) => {
          const diff = ((m.deg - h + 540) % 360) - 180
          const opacity = Math.max(0.2, 1 - Math.abs(diff) / 60)
          return (
            <span key={i} className="flex flex-col items-center px-1.5" style={{ opacity }}>
              <span
                className={`text-[8px] ${m.label === 'N' ? 'text-signal-400 font-bold' : m.label === 'E' ? 'text-signal-400' : 'text-white/60'}`}
              >
                {m.label}
              </span>
            </span>
          )
        })}
      </div>
      <div className="mt-0.5 text-center font-mono text-[14px] font-bold text-white">
        {String(h).padStart(3, '0')}°
      </div>
    </div>
  )
}

function HazardLabel() {
  const { navigation, obstacles } = useSim()
  if (obstacles.length === 0 || navigation.risk === 'SAFE') return null

  const dist = navigation.hazardDistance
  const distStr = dist < Infinity ? `${Math.round(dist)}m` : '—'

  return (
    <div className="absolute left-1/2 top-20 z-10 -translate-x-1/2 rounded-lg border border-critical-500/30 bg-black/60 px-3 py-2 font-mono text-[10px] text-white/90 backdrop-blur-sm">
      <div className="flex items-center gap-2">
        <span className="text-critical-400">⚠</span>
        <span className="font-bold uppercase tracking-wider text-critical-400">Hazard</span>
        <span className="font-bold text-white">{distStr}</span>
      </div>
    </div>
  )
}

function AlternativeRouteLabel() {
  const { navigation } = useSim()
  if (!navigation.recommendedRoute || navigation.risk === 'SAFE') return null

  return (
    <div className="absolute right-3 top-20 z-10 rounded-lg border border-signal-500/30 bg-black/60 px-3 py-2 font-mono text-[10px] text-white/90 backdrop-blur-sm">
      <div className="flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-signal-500" />
        <span className="font-bold uppercase tracking-wider text-signal-400">
          Alternative Route
        </span>
        <span className="font-bold text-signal-400">SAFE</span>
      </div>
    </div>
  )
}

function Legend() {
  return (
    <div className="absolute bottom-3 left-3 z-10 hidden rounded-lg border border-white/10 bg-black/50 px-3 py-2 font-mono text-[9px] text-white/80 backdrop-blur-sm sm:block">
      <p className="mb-1 text-[8px] font-bold uppercase tracking-widest text-white/50">Legend</p>
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-2">
          <span className="inline-block h-0 w-4 border-t-2 border-dashed border-white" />
          <span className="text-white/70">Current Route (Unsafe)</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block h-0 w-4 border-t-2 border-dashed border-signal-500" />
          <span className="text-white/70">Alternative Route (Safe)</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block h-2 w-2 rounded-full border border-critical-500 bg-critical-500/30" />
          <span className="text-white/70">Hazard Zone</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block h-2 w-2 rounded-sm bg-[#1a6090]" />
          <span className="text-white/70">Vessel</span>
        </div>
      </div>
    </div>
  )
}

function RadarMinimap() {
  const { obstacles, navigation } = useSim()

  const size = 120
  const cx = size / 2
  const cy = size / 2
  const scale = 0.065

  const vesselDot = { x: cx, y: cy + 8 }

  const hazardDots = obstacles.map((obs) => ({
    x: cx + obs.center.x * scale,
    y: cy + 8 - obs.center.y * scale,
    r: obs.radius * scale,
  }))

  const routePoints = navigation.currentRoute.points.map((p) => ({
    x: cx + p.x * scale,
    y: cy + 8 - p.y * scale,
  }))

  const altPoints = navigation.recommendedRoute?.points.map((p) => ({
    x: cx + p.x * scale,
    y: cy + 8 - p.y * scale,
  }))

  return (
    <div className="absolute bottom-3 right-3 z-10 hidden rounded-lg border border-white/10 bg-black/60 p-2 backdrop-blur-sm md:block">
      <p className="mb-1 text-center font-mono text-[8px] font-bold uppercase tracking-widest text-white/50">
        Radar
      </p>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <rect x={0} y={0} width={size} height={size} fill="#0a1a2e" rx={4} />
        <circle cx={cx} cy={cy + 8} r={20} fill="none" stroke="#ffffff10" strokeWidth={0.5} />
        <circle cx={cx} cy={cy + 8} r={40} fill="none" stroke="#ffffff10" strokeWidth={0.5} />
        <circle cx={cx} cy={cy + 8} r={55} fill="none" stroke="#ffffff10" strokeWidth={0.5} />

        {routePoints.length >= 2 && (
          <polyline
            points={routePoints.map((p) => `${p.x},${p.y}`).join(' ')}
            fill="none"
            stroke={navigation.risk === 'SAFE' ? '#5eead4' : '#ffffff'}
            strokeWidth={1}
            strokeDasharray={navigation.risk !== 'SAFE' ? '3,2' : 'none'}
            opacity={0.7}
          />
        )}

        {altPoints && altPoints.length >= 2 && (
          <polyline
            points={altPoints.map((p) => `${p.x},${p.y}`).join(' ')}
            fill="none"
            stroke="#22c55e"
            strokeWidth={1.2}
            strokeDasharray="3,2"
            opacity={0.8}
          />
        )}

        {hazardDots.map((h, i) => (
          <circle
            key={i}
            cx={h.x}
            cy={h.y}
            r={h.r}
            fill="#dc262630"
            stroke="#dc262680"
            strokeWidth={0.8}
          />
        ))}

        <polygon
          points={`${vesselDot.x},${vesselDot.y - 5} ${vesselDot.x - 3},${vesselDot.y + 3} ${vesselDot.x + 3},${vesselDot.y + 3}`}
          fill="#5eead4"
          stroke="#5eead4"
          strokeWidth={0.5}
        />
      </svg>
    </div>
  )
}

/* ── Main Export ───────────────────────────────────────────────────── */

export function OceanEnvironment({
  headingDeg,
  rollDeg,
  pitchDeg,
  online,
  telemetryFresh,
  dataMode = 'hardware',
}: OceanEnvironmentProps) {
  const reducedMotion = usePrefersReducedMotion()
  // The backend retains the last telemetry sample while marking it stale, so
  // using that sample freezes attitude instead of snapping the vessel to zero.
  const heading = dataMode === 'simulation' ? 0 : (headingDeg ?? 0)
  const roll = dataMode === 'simulation' ? 0 : (rollDeg ?? 0)
  const pitch = dataMode === 'simulation' ? 0 : (pitchDeg ?? 0)

  return (
    <div className="relative h-[380px] w-full overflow-hidden rounded-xl border border-abyss-600/40 bg-[#7ab8d8] sm:h-[440px] xl:h-[500px]">
      <Canvas
        camera={{ position: [0, 7.0, 12.0], fov: 50, near: 0.1, far: 250 }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, alpha: false }}
        onCreated={({ gl }) => {
          gl.toneMapping = THREE.ACESFilmicToneMapping
          gl.toneMappingExposure = 1.3
        }}
      >
        <Suspense fallback={null}>
          <SceneContent
            headingRad={degToRad(heading)}
            rollRad={degToRad(roll)}
            pitchRad={degToRad(pitch)}
            online={online}
            reducedMotion={reducedMotion}
          />
        </Suspense>
      </Canvas>

      {/* HTML Overlays */}
      <VesselStatusOverlay
        headingDeg={dataMode === 'simulation' ? 0 : heading}
        rollDeg={dataMode === 'simulation' ? 0 : roll}
        pitchDeg={dataMode === 'simulation' ? 0 : pitch}
        telemetryFresh={dataMode === 'simulation' || telemetryFresh}
      />
      <HeadingIndicator headingDeg={headingDeg} />
      <HazardLabel />
      <AlternativeRouteLabel />
      <Legend />
      <RadarMinimap />

      <div className="absolute right-3 top-3 z-10 flex items-center gap-1.5 rounded border border-signal-500/30 bg-black/50 px-2 py-1 font-mono text-[9px] font-bold uppercase tracking-widest text-signal-400 backdrop-blur-sm">
        <span
          className={`h-1.5 w-1.5 rounded-full ${telemetryFresh || dataMode === 'simulation' ? 'bg-signal-500' : 'bg-warning-500'}`}
        />
        {dataMode === 'simulation'
          ? 'Simulated Environment'
          : telemetryFresh
            ? 'Live Hardware Attitude'
            : 'Hardware Attitude Held'}
      </div>
    </div>
  )
}
