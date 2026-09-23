import type { Vector3 } from '@/types/hardware'

/**
 * Attitude derivations shared by The Watch's Operational View.
 *
 * These mirror the formulas already used by the existing hardware components
 * (HMC5883LCompass for heading, MPU6050Vessel.tiltAngle for roll/pitch) so
 * there is exactly ONE derivation per quantity across the app — no second
 * pipeline, no simulated values.
 */

const G = 9.80665

/** Compass heading in degrees [0, 360) from the magnetometer horizontal field. */
export function headingFromField(mf: Vector3 | null | undefined): number | null {
  if (!mf) return null
  const h = (Math.atan2(mf.y, mf.x) * 180) / Math.PI + 360
  return Number.isFinite(h) ? h % 360 : null
}

function tiltAngle(accel: number, other: number): number {
  return (Math.atan2(accel, Math.abs(other) + G) * 180) / Math.PI
}

/** Roll in degrees from live accelerometer (same formula as MPU6050Vessel). */
export function rollFromAccel(a: Vector3 | null | undefined): number | null {
  if (!a) return null
  const r = tiltAngle(a.y, a.z)
  return Number.isFinite(r) ? r : null
}

/** Pitch in degrees from live accelerometer (same formula as MPU6050Vessel). */
export function pitchFromAccel(a: Vector3 | null | undefined): number | null {
  if (!a) return null
  const p = tiltAngle(a.x, a.z)
  return Number.isFinite(p) ? p : null
}

/** Shortest signed angular distance a→b in degrees, in (-180, 180]. */
export function shortestAngleDelta(fromDeg: number, toDeg: number): number {
  return ((toDeg - fromDeg + 540) % 360) - 180
}
