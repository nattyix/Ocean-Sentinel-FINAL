/* ------------------------------------------------------------------ */
/*  Navigation World Model — 2D coordinate system for Step 3.          */
/*  All navigation math uses these types and functions.                */
/*  The rendering layer converts world → Three.js positions.           */
/* ------------------------------------------------------------------ */

export interface Vec2 {
  x: number
  y: number
}

export interface HazardZone {
  id: string
  center: Vec2
  radius: number
  label: string
}

export interface Route {
  points: Vec2[]
  distance: number
  minClearance: number
}

export type RiskLevel = 'SAFE' | 'MODERATE' | 'HIGH' | 'CRITICAL'

export interface NavigationResult {
  risk: RiskLevel
  currentRoute: Route
  recommendedRoute: Route | null
  hazardDistance: number
  routeClearance: number
  explanation: string
  recommendedHeading: number | null
}

export function dist(a: Vec2, b: Vec2): number {
  const dx = a.x - b.x
  const dy = a.y - b.y
  return Math.sqrt(dx * dx + dy * dy)
}

export function add(a: Vec2, b: Vec2): Vec2 {
  return { x: a.x + b.x, y: a.y + b.y }
}

export function sub(a: Vec2, b: Vec2): Vec2 {
  return { x: a.x - b.x, y: a.y - b.y }
}

export function scale(v: Vec2, s: number): Vec2 {
  return { x: v.x * s, y: v.y * s }
}

export function normalize(v: Vec2): Vec2 {
  const len = Math.sqrt(v.x * v.x + v.y * v.y)
  if (len < 1e-10) return { x: 0, y: 1 }
  return { x: v.x / len, y: v.y / len }
}

/** Generate a straight-line route from start along heading for `length` units. */
export function straightRoute(start: Vec2, headingDeg: number, length: number): Route {
  const rad = (headingDeg * Math.PI) / 180
  const dir = { x: Math.sin(rad), y: Math.cos(rad) }
  const end = add(start, scale(dir, length))
  return { points: [start, end], distance: length, minClearance: Infinity }
}

/** Distance from point to line segment AB. */
export function pointToSegmentDist(p: Vec2, a: Vec2, b: Vec2): number {
  const ab = sub(b, a)
  const ap = sub(p, a)
  const abLenSq = ab.x * ab.x + ab.y * ab.y
  if (abLenSq < 1e-10) return dist(p, a)
  let t = (ap.x * ab.x + ap.y * ab.y) / abLenSq
  t = Math.max(0, Math.min(1, t))
  const closest = add(a, scale(ab, t))
  return dist(p, closest)
}

/** Minimum distance from a hazard zone to a route (series of segments). */
export function routeClearance(route: Route, hazard: HazardZone): number {
  let minD = Infinity
  for (let i = 0; i < route.points.length - 1; i++) {
    const d = pointToSegmentDist(hazard.center, route.points[i]!, route.points[i + 1]!)
    minD = Math.min(minD, d)
  }
  // Preserve signed clearance: negative means the projected route enters the
  // hazard zone, which is required to distinguish HIGH from CRITICAL.
  return minD - hazard.radius
}

/** Evaluate risk based on clearance. Thresholds in world units (meters). */
export function evaluateRisk(clearance: number): RiskLevel {
  if (clearance >= 150) return 'SAFE'
  if (clearance >= 50) return 'MODERATE'
  if (clearance >= 0) return 'HIGH'
  return 'CRITICAL'
}

/** Convert heading in degrees to a Vec2 direction vector. */
export function headingToDir(headingDeg: number): Vec2 {
  const rad = (headingDeg * Math.PI) / 180
  return { x: Math.sin(rad), y: Math.cos(rad) }
}

/** Convert a Vec2 direction to heading in degrees [0, 360). */
export function dirToHeading(dir: Vec2): number {
  return ((Math.atan2(dir.x, dir.y) * 180) / Math.PI + 360) % 360
}

/** Signed angle from direction A to direction B in degrees (-180, 180]. */
export function signedAngleDeg(from: Vec2, to: Vec2): number {
  const cross = from.x * to.y - from.y * to.x
  const dot = from.x * to.x + from.y * to.y
  return (Math.atan2(cross, dot) * 180) / Math.PI
}

/** Find the nearest point on a route to a given point, return its fraction along the route [0,1]. */
export function nearestPointFraction(route: Route, p: Vec2): number {
  let bestFrac = 0
  let bestDist = Infinity
  let totalDist = 0
  const totalLen = route.distance
  if (totalLen < 1e-10) return 0
  for (let i = 0; i < route.points.length - 1; i++) {
    const current = route.points[i]!
    const next = route.points[i + 1]!
    const segLen = dist(current, next)
    const mid = add(current, scale(sub(next, current), 0.5))
    const d = dist(mid, p)
    if (d < bestDist) {
      bestDist = d
      bestFrac = (totalDist + segLen * 0.5) / totalLen
    }
    totalDist += segLen
  }
  return bestFrac
}
