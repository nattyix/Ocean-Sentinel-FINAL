/* ------------------------------------------------------------------ */
/*  Risk Calculation + Route Evaluation — Step 3 navigation engine.    */
/*  Combines world model, pathfinding, and risk thresholds.            */
/*  All values are explicit, documented, and configurable.             */
/* ------------------------------------------------------------------ */

import type { Vec2, HazardZone, Route, RiskLevel, NavigationResult } from './navWorld'
import { dist, straightRoute, routeClearance, evaluateRisk, sub } from './navWorld'
import { findPath, simplifyRoute } from './pathfinding'

/* ------------------------------------------------------------------ */
/*  Risk thresholds (meters). Documented, not arbitrary.               */
/* ------------------------------------------------------------------ */

/** Route length to project for collision check. */
const ROUTE_PROJECTION = 600

/** Safety margin around obstacles for pathfinding. */
const PATHFINDING_MARGIN = 30

/* ------------------------------------------------------------------ */
/*  Full navigation evaluation                                         */
/* ------------------------------------------------------------------ */

export function evaluateNavigation(
  vesselPos: Vec2,
  headingDeg: number,
  obstacles: HazardZone[],
  destination: Vec2,
): NavigationResult {
  const currentRoute = straightRoute(vesselPos, headingDeg, ROUTE_PROJECTION)

  if (obstacles.length === 0) {
    const routeToDest = findRouteToDestination(vesselPos, destination, [])
    return {
      risk: 'SAFE',
      currentRoute,
      recommendedRoute: routeToDest,
      hazardDistance: Infinity,
      routeClearance: Infinity,
      explanation: 'No hazards detected. Route is clear.',
      recommendedHeading: headingDeg,
    }
  }

  let worstClearance = Infinity
  let nearestHazardDist = Infinity
  for (const obs of obstacles) {
    const clearance = routeClearance(currentRoute, obs)
    worstClearance = Math.min(worstClearance, clearance)
    const d = dist(vesselPos, obs.center) - obs.radius
    nearestHazardDist = Math.min(nearestHazardDist, d)
  }

  const risk = evaluateRisk(worstClearance)

  if (risk === 'SAFE') {
    return {
      risk,
      currentRoute,
      recommendedRoute: findRouteToDestination(vesselPos, destination, obstacles),
      hazardDistance: nearestHazardDist,
      routeClearance: worstClearance,
      explanation: `Route clear. Nearest hazard ${Math.round(nearestHazardDist)}m away.`,
      recommendedHeading: headingDeg,
    }
  }

  let recommendedRoute = findPath(vesselPos, destination, obstacles, PATHFINDING_MARGIN)
  let recommendedHeading: number | null = null
  if (recommendedRoute) {
    recommendedRoute = simplifyRoute(recommendedRoute)
    const lastSeg = sub(
      recommendedRoute.points[Math.min(1, recommendedRoute.points.length - 1)]!,
      recommendedRoute.points[0]!,
    )
    if (dist(lastSeg, { x: 0, y: 0 }) > 0.1) {
      recommendedHeading = ((Math.atan2(lastSeg.x, lastSeg.y) * 180) / Math.PI + 360) % 360
    }
  }
  const clearanceStr =
    worstClearance >= 0
      ? `${Math.round(worstClearance)}m`
      : `${Math.round(Math.abs(worstClearance))}m inside hazard zone`
  const routeDecision = recommendedRoute
    ? 'Alternative route calculated.'
    : 'No safe alternative route was found.'
  const explanation = `Current route ${risk === 'CRITICAL' ? 'enters' : 'approaches'} hazard zone. Clearance: ${clearanceStr}. ${routeDecision}`

  return {
    risk,
    currentRoute,
    recommendedRoute,
    hazardDistance: nearestHazardDist,
    routeClearance: worstClearance,
    explanation,
    recommendedHeading,
  }
}

function findRouteToDestination(
  start: Vec2,
  destination: Vec2,
  obstacles: HazardZone[],
): Route | null {
  return findPath(start, destination, obstacles, PATHFINDING_MARGIN)
}

/**
 * Check if a risk transition warrants an alert.
 * Only generates alerts on state CHANGE, not every frame.
 */
export function shouldAlert(prev: RiskLevel, next: RiskLevel): boolean {
  if (prev === next) return false
  if (next === 'SAFE' && prev !== 'SAFE') return true
  if (next !== 'SAFE') return true
  return false
}

/** Severity for SentinelEvents given a risk level. */
export function riskSeverity(risk: RiskLevel): 'info' | 'success' | 'warning' | 'critical' {
  switch (risk) {
    case 'SAFE':
      return 'success'
    case 'MODERATE':
      return 'warning'
    case 'HIGH':
      return 'warning'
    case 'CRITICAL':
      return 'critical'
  }
}

/** Voice message for a risk transition. */
export function riskVoiceMessage(risk: RiskLevel, clearance: number): string | null {
  switch (risk) {
    case 'SAFE':
      return null
    case 'MODERATE':
      return `Warning. Hazard detected. Current route approaches hazard zone with ${Math.round(clearance)} meters clearance.`
    case 'HIGH':
      return `Alert. Hazard detected ahead. Current route is unsafe. Alternative route recommended.`
    case 'CRITICAL':
      return `Critical alert. Vessel is inside or very close to hazard zone. Immediate course alteration required.`
  }
}
