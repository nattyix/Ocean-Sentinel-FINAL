/* ------------------------------------------------------------------ */
/*  A* Pathfinding — grid-based route finding around obstacles.        */
/*  Used by Step 3 to calculate alternative safe routes.               */
/* ------------------------------------------------------------------ */

import type { Vec2, HazardZone, Route } from './navWorld'
import { dist } from './navWorld'

const CELL_SIZE = 10
const GRID_W = 200
const GRID_H = 200
const ORIGIN_X = GRID_W / 2
const ORIGIN_Y = 20

interface Cell {
  x: number
  y: number
  g: number
  f: number
  parent: Cell | null
}

function worldToGrid(wx: number, wy: number): [number, number] {
  const gx = Math.round(wx / CELL_SIZE + ORIGIN_X)
  const gy = Math.round(wy / CELL_SIZE + ORIGIN_Y)
  return [Math.max(0, Math.min(GRID_W - 1, gx)), Math.max(0, Math.min(GRID_H - 1, gy))]
}

function gridToWorld(gx: number, gy: number): Vec2 {
  return { x: (gx - ORIGIN_X) * CELL_SIZE, y: (gy - ORIGIN_Y) * CELL_SIZE }
}

function heuristic(a: Cell, b: { gx: number; gy: number }): number {
  const dx = Math.abs(a.x - b.gx)
  const dy = Math.abs(a.y - b.gy)
  return Math.max(dx, dy) + (Math.SQRT2 - 1) * Math.min(dx, dy)
}

const DIRS: [number, number][] = [
  [0, 1],
  [0, -1],
  [1, 0],
  [-1, 0],
  [1, 1],
  [1, -1],
  [-1, 1],
  [-1, -1],
]

function isBlocked(gx: number, gy: number, obstacles: HazardZone[], margin: number): boolean {
  const w = gridToWorld(gx, gy)
  for (const obs of obstacles) {
    if (dist(w, obs.center) < obs.radius + margin) return true
  }
  return false
}

/**
 * A* pathfinding on a 2D grid.
 * Returns a Route (series of world-space waypoints) or null if no path found.
 */
export function findPath(
  start: Vec2,
  goal: Vec2,
  obstacles: HazardZone[],
  safetyMargin: number = 30,
): Route | null {
  const [sgx, sgy] = worldToGrid(start.x, start.y)
  const [ggx, ggy] = worldToGrid(goal.x, goal.y)

  if (isBlocked(sgx, sgy, obstacles, safetyMargin)) return null
  if (isBlocked(ggx, ggy, obstacles, safetyMargin)) return null

  const key = (x: number, y: number) => y * GRID_W + x
  const open = new Map<number, Cell>()
  const closed = new Set<number>()

  const startCell: Cell = { x: sgx, y: sgy, g: 0, f: 0, parent: null }
  startCell.f = heuristic(startCell, { gx: ggx, gy: ggy })
  open.set(key(sgx, sgy), startCell)

  let iterations = 0
  const MAX_ITER = 8000

  while (open.size > 0 && iterations < MAX_ITER) {
    iterations++

    let bestKey = -1
    let bestF = Infinity
    for (const [k, c] of open) {
      if (c.f < bestF) {
        bestF = c.f
        bestKey = k
      }
    }

    const current = open.get(bestKey)!
    open.delete(bestKey)

    if (current.x === ggx && current.y === ggy) {
      const path: Vec2[] = []
      let node: Cell | null = current
      while (node) {
        path.unshift(gridToWorld(node.x, node.y))
        node = node.parent
      }
      let totalDist = 0
      for (let i = 0; i < path.length - 1; i++) {
        totalDist += dist(path[i]!, path[i + 1]!)
      }
      return { points: path, distance: totalDist, minClearance: Infinity }
    }

    closed.add(bestKey)

    for (const [dx, dy] of DIRS) {
      const nx = current.x + dx
      const ny = current.y + dy
      const nk = key(nx, ny)

      if (nx < 0 || nx >= GRID_W || ny < 0 || ny >= GRID_H) continue
      if (closed.has(nk)) continue
      if (isBlocked(nx, ny, obstacles, safetyMargin)) continue
      if (
        dx !== 0 &&
        dy !== 0 &&
        (isBlocked(current.x + dx, current.y, obstacles, safetyMargin) ||
          isBlocked(current.x, current.y + dy, obstacles, safetyMargin))
      ) {
        continue
      }

      const moveCost = dx !== 0 && dy !== 0 ? 1.414 : 1.0
      const ng = current.g + moveCost

      const existing = open.get(nk)
      if (existing && ng >= existing.g) continue

      const cell: Cell = { x: nx, y: ny, g: ng, f: 0, parent: current }
      cell.f = ng + heuristic(cell, { gx: ggx, gy: ggy })
      open.set(nk, cell)
    }
  }

  return null
}

/**
 * Simplify a route by removing collinear points.
 */
export function simplifyRoute(route: Route, tolerance: number = 2): Route {
  if (route.points.length <= 2) return route

  const result: Vec2[] = [route.points[0]!]
  for (let i = 1; i < route.points.length - 1; i++) {
    const prev = result[result.length - 1]
    const next = route.points[i + 1]!
    const curr = route.points[i]!
    const d = pointLineDist(curr, prev!, next)
    if (d > tolerance) {
      result.push(curr)
    }
  }
  result.push(route.points[route.points.length - 1]!)

  let totalDist = 0
  for (let i = 0; i < result.length - 1; i++) {
    totalDist += dist(result[i]!, result[i + 1]!)
  }
  return { points: result, distance: totalDist, minClearance: route.minClearance }
}

function pointLineDist(p: Vec2, a: Vec2, b: Vec2): number {
  const abx = b.x - a.x
  const aby = b.y - a.y
  const lenSq = abx * abx + aby * aby
  if (lenSq < 1e-10) return dist(p, a)
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * abx + (p.y - a.y) * aby) / lenSq))
  const proj = { x: a.x + t * abx, y: a.y + t * aby }
  return dist(p, proj)
}
