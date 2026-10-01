import type { Vector3 } from '@/types/hardware'

export function vectorMagnitude(vector: Vector3): number {
  return Math.sqrt(vector.x ** 2 + vector.y ** 2 + vector.z ** 2)
}

export function packetAge(receivedAt: string): string {
  const seconds = Math.max(0, (Date.now() - new Date(receivedAt).getTime()) / 1000)
  return seconds < 60 ? `${seconds.toFixed(1)}s` : `${(seconds / 60).toFixed(1)}m`
}
