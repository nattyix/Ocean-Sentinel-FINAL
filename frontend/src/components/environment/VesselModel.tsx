import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

interface VesselModelProps {
  headingRad: number
  rollRad: number
  pitchRad: number
  online: boolean
}

/**
 * Create a proper boat-hull shape using cross-sections along the length.
 * Bow tapers to a point, stern is flat.
 * Returns a BufferGeometry with correct normals.
 */
function createHullGeometry(): THREE.BufferGeometry {
  const positions: number[] = []
  const indices: number[] = []

  const freeboard = 0.1
  const draft = 0.16

  // Cross-sections: [z, halfBeam]
  const sections: [number, number][] = [
    [-1.8, 0.0],
    [-1.6, 0.04],
    [-1.35, 0.1],
    [-1.05, 0.18],
    [-0.65, 0.26],
    [-0.2, 0.3],
    [0.25, 0.31],
    [0.7, 0.29],
    [1.1, 0.26],
    [1.4, 0.23],
    [1.7, 0.21],
  ]

  const vps = 5

  for (const [z, hw] of sections) {
    positions.push(0, -draft, z)
    positions.push(-hw, 0, z)
    positions.push(-hw * 1.06, freeboard, z)
    positions.push(hw * 1.06, freeboard, z)
    positions.push(hw, 0, z)
  }

  const n = sections.length

  for (let i = 0; i < n - 1; i++) {
    const a = i * vps
    const b = (i + 1) * vps

    indices.push(a, b, a + 1)
    indices.push(b, b + 1, a + 1)

    indices.push(a, a + 4, b)
    indices.push(b, a + 4, b + 4)

    indices.push(a + 1, b + 1, a + 2)
    indices.push(b + 1, b + 2, a + 2)

    indices.push(a + 3, a + 4, b + 3)
    indices.push(b + 3, a + 4, b + 4)

    indices.push(a + 2, b + 2, a + 3)
    indices.push(b + 2, b + 3, a + 3)
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function WakeTrail({ online }: { online: boolean }) {
  const meshRef = useRef<THREE.Mesh>(null)
  const phase = useRef(0)

  useFrame((_, delta) => {
    phase.current += delta * 2.0
    const m = meshRef.current
    if (!m) return
    const mat = m.material as THREE.MeshBasicMaterial
    mat.opacity = online ? 0.12 + Math.sin(phase.current) * 0.04 : 0.04
  })

  const wakeGeom = useMemo(() => {
    const shape = new THREE.Shape()
    shape.moveTo(0, 0)
    shape.lineTo(-0.8, 4.5)
    shape.lineTo(-0.15, 4.5)
    shape.lineTo(0, 1.2)
    shape.lineTo(0.15, 4.5)
    shape.lineTo(0.8, 4.5)
    shape.lineTo(0, 0)
    return new THREE.ShapeGeometry(shape)
  }, [])

  return (
    <mesh
      ref={meshRef}
      geometry={wakeGeom}
      position={[0, -0.06, 2.0]}
      rotation={[-Math.PI / 2, 0, 0]}
    >
      <meshBasicMaterial
        color="#c8e4f8"
        transparent
        opacity={0.12}
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  )
}

function BowWave({ online }: { online: boolean }) {
  const meshRef = useRef<THREE.Mesh>(null)
  const phase = useRef(0)

  useFrame((_, delta) => {
    phase.current += delta * 3.0
    const m = meshRef.current
    if (!m) return
    const mat = m.material as THREE.MeshBasicMaterial
    mat.opacity = online ? 0.08 + Math.sin(phase.current) * 0.03 : 0.02
  })

  return (
    <mesh ref={meshRef} position={[0, -0.06, -2.1]} rotation={[-Math.PI / 2, 0, 0]}>
      <ringGeometry args={[0.5, 1.2, 16, 1, 0, Math.PI]} />
      <meshBasicMaterial
        color="#d8eefc"
        transparent
        opacity={0.08}
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  )
}

export function VesselModel({ headingRad, rollRad, pitchRad, online }: VesselModelProps) {
  const groupRef = useRef<THREE.Group>(null)
  const currentRot = useRef({ h: 0, r: 0, p: 0 })

  useFrame((_, delta) => {
    const g = groupRef.current
    if (!g) return
    const c = currentRot.current
    const lerp = 1 - Math.pow(0.003, delta)

    c.h += (headingRad - c.h) * lerp
    c.r += (rollRad - c.r) * lerp
    c.p += (pitchRad - c.p) * lerp

    g.rotation.set(c.p, c.h, c.r)
  })

  const hullGeo = useMemo(() => createHullGeometry(), [])

  const hullColor = online ? '#3a4a5a' : '#4a5a68'
  const hullBottom = online ? '#2a3a48' : '#3a4a58'
  const deckColor = online ? '#5a6878' : '#4a5868'
  const cabinColor = online ? '#4a5a6a' : '#3e4e5e'
  const windowColor = online ? '#80c8e8' : '#5a7888'
  const mastColor = online ? '#3a4a5a' : '#4a5a68'
  const stripeColor = online ? '#cc3333' : '#685858'
  const lightGreen = online ? '#00e060' : '#3a5a48'
  const lightRed = online ? '#e03030' : '#5a3a3a'
  const lightWhite = online ? '#ffffff' : '#607080'
  const railingColor = online ? '#7a8898' : '#5a6870'

  return (
    <group ref={groupRef} position={[0, 0, 0]}>
      {/* Hull — custom boat shape */}
      <mesh geometry={hullGeo}>
        <meshStandardMaterial
          color={hullColor}
          roughness={0.75}
          metalness={0.15}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Red waterline stripe */}
      <mesh position={[0, -0.01, 0]}>
        <boxGeometry args={[0.64, 0.02, 3.4]} />
        <meshStandardMaterial color={stripeColor} roughness={0.5} />
      </mesh>

      {/* Dark hull bottom below waterline */}
      <mesh position={[0, -0.1, 0]}>
        <boxGeometry args={[0.56, 0.06, 3.3]} />
        <meshStandardMaterial color={hullBottom} roughness={0.6} metalness={0.1} />
      </mesh>

      {/* Main deck surface */}
      <mesh position={[0, 0.1, -0.1]}>
        <boxGeometry args={[0.54, 0.02, 2.8]} />
        <meshStandardMaterial color={deckColor} roughness={0.85} />
      </mesh>

      {/* Forward deck (narrower, follows hull taper) */}
      <mesh position={[0, 0.1, -1.3]}>
        <boxGeometry args={[0.36, 0.02, 0.6]} />
        <meshStandardMaterial color={deckColor} roughness={0.85} />
      </mesh>

      {/* Bridge — primary superstructure */}
      <mesh position={[0, 0.26, 0.2]}>
        <boxGeometry args={[0.4, 0.2, 0.6]} />
        <meshStandardMaterial color={cabinColor} roughness={0.65} metalness={0.12} />
      </mesh>

      {/* Bridge roof */}
      <mesh position={[0, 0.37, 0.2]}>
        <boxGeometry args={[0.44, 0.02, 0.64]} />
        <meshStandardMaterial color={deckColor} roughness={0.7} />
      </mesh>

      {/* Bridge front windows */}
      <mesh position={[0, 0.28, -0.099]}>
        <planeGeometry args={[0.3, 0.1]} />
        <meshStandardMaterial color={windowColor} emissive={windowColor} emissiveIntensity={0.4} />
      </mesh>

      {/* Bridge side windows — starboard */}
      <mesh position={[0.201, 0.28, 0.2]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[0.4, 0.08]} />
        <meshStandardMaterial color={windowColor} emissive={windowColor} emissiveIntensity={0.3} />
      </mesh>

      {/* Bridge side windows — port */}
      <mesh position={[-0.201, 0.28, 0.2]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[0.4, 0.08]} />
        <meshStandardMaterial color={windowColor} emissive={windowColor} emissiveIntensity={0.3} />
      </mesh>

      {/* Cabin aft */}
      <mesh position={[0, 0.22, 0.7]}>
        <boxGeometry args={[0.34, 0.14, 0.35]} />
        <meshStandardMaterial color={cabinColor} roughness={0.65} metalness={0.12} />
      </mesh>

      {/* Mast */}
      <mesh position={[0, 0.52, 0.2]}>
        <cylinderGeometry args={[0.018, 0.018, 0.35, 6]} />
        <meshStandardMaterial color={mastColor} roughness={0.5} metalness={0.2} />
      </mesh>

      {/* Radar dome */}
      <mesh position={[0, 0.72, 0.2]}>
        <sphereGeometry args={[0.06, 8, 6]} />
        <meshStandardMaterial color={mastColor} roughness={0.4} metalness={0.25} />
      </mesh>

      {/* Antenna */}
      <mesh position={[0.08, 0.65, 0.18]}>
        <cylinderGeometry args={[0.006, 0.006, 0.25, 4]} />
        <meshStandardMaterial color="#8a9aaa" roughness={0.5} />
      </mesh>

      {/* Railings — starboard */}
      <mesh position={[0.28, 0.16, -0.4]}>
        <boxGeometry args={[0.012, 0.08, 1.8]} />
        <meshStandardMaterial color={railingColor} roughness={0.5} metalness={0.25} />
      </mesh>

      {/* Railings — port */}
      <mesh position={[-0.28, 0.16, -0.4]}>
        <boxGeometry args={[0.012, 0.08, 1.8]} />
        <meshStandardMaterial color={railingColor} roughness={0.5} metalness={0.25} />
      </mesh>

      {/* Railings — bow */}
      <mesh position={[0, 0.16, -1.55]}>
        <boxGeometry args={[0.32, 0.08, 0.012]} />
        <meshStandardMaterial color={railingColor} roughness={0.5} metalness={0.25} />
      </mesh>

      {/* Nav light — starboard bow (green) */}
      <mesh position={[0.3, 0.09, -1.55]}>
        <sphereGeometry args={[0.02, 6, 4]} />
        <meshStandardMaterial color={lightGreen} emissive={lightGreen} emissiveIntensity={2.0} />
      </mesh>

      {/* Nav light — port stern (red) */}
      <mesh position={[-0.24, 0.09, 1.65]}>
        <sphereGeometry args={[0.02, 6, 4]} />
        <meshStandardMaterial color={lightRed} emissive={lightRed} emissiveIntensity={2.0} />
      </mesh>

      {/* Masthead light */}
      <mesh position={[0, 0.78, 0.2]}>
        <sphereGeometry args={[0.02, 6, 4]} />
        <meshStandardMaterial color={lightWhite} emissive={lightWhite} emissiveIntensity={1.5} />
      </mesh>

      {/* Stern light */}
      <mesh position={[0, 0.14, 1.72]}>
        <sphereGeometry args={[0.015, 6, 4]} />
        <meshStandardMaterial color={lightWhite} emissive={lightWhite} emissiveIntensity={1.0} />
      </mesh>

      {/* Wake trail */}
      <WakeTrail online={online} />

      {/* Bow wave */}
      <BowWave online={online} />
    </group>
  )
}
