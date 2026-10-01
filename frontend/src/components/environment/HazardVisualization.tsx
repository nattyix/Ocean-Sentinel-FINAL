import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { Line } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import { useSim } from './SimContext'

const WORLD_SCALE = 0.06

function worldToScene(wx: number, wy: number): [number, number, number] {
  return [wx * WORLD_SCALE, 0, -wy * WORLD_SCALE]
}

/** Create irregular low-poly rock — wide and low, like a natural ocean rock outcrop */
function createRockGeometry(radius: number, height: number, seed: number): THREE.BufferGeometry {
  const segments = 8
  const rings = 3
  const vertices: number[] = []
  const indices: number[] = []

  let s = seed * 1000 + 7
  const rand = () => {
    s = (s * 9301 + 49297) % 233280
    return s / 233280
  }

  for (let r = 0; r <= rings; r++) {
    const t = r / rings
    const widthFactor = 1.0 - t * 0.35
    const ringRadius = radius * widthFactor * (0.8 + rand() * 0.35)
    const y = t * height

    for (let seg = 0; seg < segments; seg++) {
      const angle = (seg / segments) * Math.PI * 2 + rand() * 0.3
      const noise = 0.65 + rand() * 0.6
      const x = Math.cos(angle) * ringRadius * noise
      const z = Math.sin(angle) * ringRadius * noise
      vertices.push(x, y, z)
    }
  }

  for (let r = 0; r < rings; r++) {
    for (let seg = 0; seg < segments; seg++) {
      const a = r * segments + seg
      const b = r * segments + ((seg + 1) % segments)
      const c = (r + 1) * segments + seg
      const d = (r + 1) * segments + ((seg + 1) % segments)
      indices.push(a, b, c)
      indices.push(b, d, c)
    }
  }

  const topCenter = vertices.length / 3
  vertices.push(0, height, 0)
  for (let seg = 0; seg < segments; seg++) {
    const a = rings * segments + seg
    const b = rings * segments + ((seg + 1) % segments)
    indices.push(topCenter, a, b)
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function PulsingHazardZone({ cx, cz, radius }: { cx: number; cz: number; radius: number }) {
  const meshRef = useRef<THREE.Mesh>(null)
  const phase = useRef(0)

  useFrame((_, delta) => {
    phase.current += delta * 1.8
    const m = meshRef.current
    if (!m) return
    const mat = m.material as THREE.MeshBasicMaterial
    mat.opacity = 0.1 + Math.sin(phase.current) * 0.05
  })

  return (
    <mesh ref={meshRef} position={[cx, 0.01, cz]} rotation={[-Math.PI / 2, 0, 0]}>
      <circleGeometry args={[radius, 48]} />
      <meshBasicMaterial
        color="#dc2626"
        opacity={0.1}
        transparent
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  )
}

function HazardObstacle({ center, radius }: { center: { x: number; y: number }; radius: number }) {
  const [cx, , cz] = worldToScene(center.x, center.y)
  const sr = radius * WORLD_SCALE

  const rockHeight = sr * 0.22
  const rockRadius = sr * 0.55

  const rockGeo = useMemo(
    () => createRockGeometry(rockRadius, rockHeight, radius),
    [rockRadius, rockHeight, radius],
  )
  const rockGeo2 = useMemo(
    () => createRockGeometry(rockRadius * 0.35, rockHeight * 0.4, radius + 1),
    [rockRadius, rockHeight, radius],
  )
  const rockGeo3 = useMemo(
    () => createRockGeometry(rockRadius * 0.25, rockHeight * 0.3, radius + 2),
    [rockRadius, rockHeight, radius],
  )

  return (
    <group>
      <PulsingHazardZone cx={cx} cz={cz} radius={sr} />

      <mesh position={[cx, 0.02, cz]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[sr * 0.4, sr, 48]} />
        <meshBasicMaterial
          color="#ef4444"
          opacity={0.08}
          transparent
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>

      <Line
        points={Array.from({ length: 49 }, (_, i) => {
          const a = (i / 48) * Math.PI * 2
          return [cx + Math.cos(a) * sr, 0.03, cz + Math.sin(a) * sr] as [number, number, number]
        })}
        color="#ef4444"
        lineWidth={1.2}
        transparent
        opacity={0.45}
      />

      {/* Main rock — low and wide */}
      <mesh position={[cx, rockHeight * 0.25, cz]} geometry={rockGeo}>
        <meshStandardMaterial color="#4a4a4a" roughness={0.92} metalness={0.08} flatShading />
      </mesh>

      {/* Secondary outcrop */}
      <mesh
        position={[cx + rockRadius * 0.35, rockHeight * 0.12, cz + rockRadius * 0.25]}
        geometry={rockGeo2}
      >
        <meshStandardMaterial color="#555555" roughness={0.88} metalness={0.08} flatShading />
      </mesh>

      {/* Tertiary small rock */}
      <mesh
        position={[cx - rockRadius * 0.3, rockHeight * 0.08, cz - rockRadius * 0.2]}
        geometry={rockGeo3}
      >
        <meshStandardMaterial color="#4e4e4e" roughness={0.9} metalness={0.08} flatShading />
      </mesh>

      {/* Wet rock base at waterline */}
      <mesh position={[cx, 0.02, cz]}>
        <cylinderGeometry args={[rockRadius * 0.6, rockRadius * 0.75, 0.06, 10]} />
        <meshStandardMaterial color="#383838" roughness={0.95} metalness={0.05} />
      </mesh>

      {/* Foam around rock base */}
      <mesh position={[cx, 0.005, cz]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[rockRadius * 0.6, rockRadius * 1.0, 32]} />
        <meshBasicMaterial
          color="#dce8f0"
          opacity={0.2}
          transparent
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>

      {/* Warning beacon */}
      <mesh position={[cx, rockHeight + 0.15, cz]}>
        <sphereGeometry args={[0.05, 8, 6]} />
        <meshStandardMaterial color="#ff3333" emissive="#ff3333" emissiveIntensity={2.0} />
      </mesh>

      <mesh position={[cx, rockHeight * 0.6 + 0.05, cz]}>
        <cylinderGeometry args={[0.01, 0.01, 0.2, 4]} />
        <meshStandardMaterial color="#888888" roughness={0.6} />
      </mesh>
    </group>
  )
}

function CurrentRoute({ points, risk }: { points: { x: number; y: number }[]; risk: string }) {
  const scenePoints = useMemo(
    () =>
      points.map((p) => [p.x * WORLD_SCALE, 0.08, -p.y * WORLD_SCALE] as [number, number, number]),
    [points],
  )

  if (scenePoints.length < 2) return null

  const isUnsafe = risk === 'HIGH' || risk === 'CRITICAL'

  return (
    <Line
      points={scenePoints}
      color={isUnsafe ? '#ffffff' : '#5eead4'}
      lineWidth={1.8}
      dashed={isUnsafe}
      dashSize={1.0}
      gapSize={0.5}
      transparent
      opacity={isUnsafe ? 0.8 : 0.65}
    />
  )
}

function AlternativeRoute({ points }: { points: { x: number; y: number }[] }) {
  const scenePoints = useMemo(
    () =>
      points.map((p) => [p.x * WORLD_SCALE, 0.1, -p.y * WORLD_SCALE] as [number, number, number]),
    [points],
  )

  if (scenePoints.length < 2) return null

  return (
    <Line
      points={scenePoints}
      color="#22c55e"
      lineWidth={2.0}
      dashed
      dashSize={0.9}
      gapSize={0.45}
      transparent
      opacity={0.85}
    />
  )
}

function DestinationMarker({ position }: { position: { x: number; y: number } }) {
  const [x, , z] = worldToScene(position.x, position.y)
  return (
    <group position={[x, 0.12, z]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.4, 0.65, 24]} />
        <meshBasicMaterial
          color="#5eead4"
          opacity={0.3}
          transparent
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.2, 16]} />
        <meshBasicMaterial
          color="#5eead4"
          opacity={0.45}
          transparent
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      <mesh position={[0, 0.15, 0]}>
        <sphereGeometry args={[0.06, 8, 6]} />
        <meshStandardMaterial color="#5eead4" emissive="#5eead4" emissiveIntensity={1.0} />
      </mesh>
    </group>
  )
}

export function HazardVisualization() {
  const { obstacles, destination, navigation } = useSim()

  return (
    <group>
      {obstacles.map((obs) => (
        <HazardObstacle key={obs.id} center={obs.center} radius={obs.radius} />
      ))}

      <CurrentRoute points={navigation.currentRoute.points} risk={navigation.risk} />

      {navigation.recommendedRoute && navigation.risk !== 'SAFE' && (
        <AlternativeRoute points={navigation.recommendedRoute.points} />
      )}

      <DestinationMarker position={destination} />
    </group>
  )
}
