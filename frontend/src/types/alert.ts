/**
 * Types mirroring backend/app/schemas/alert.py.
 *
 * These are application-level software alerts generated from Fusion results.
 * They are separate from physical hardware commands.
 */

export type AlertLevel = 'info' | 'advisory' | 'urgent'

export interface AlertResponse {
  id: number
  created_at: string
  alert_level: AlertLevel
  risk_tier: string
  risk_score: number
  confidence: number
  title: string
  message: string
  affected_modules: string[]
  evidence: string[]
  consistency: {
    consistency_score: number
    consistency_level: string
    available_modules: string[]
    risk_scores: Record<string, number>
    highest_risk_module: string | null
    lowest_risk_module: string | null
    risk_score_range: number
    standard_deviation: number
    disagreement_modules: string[]
  } | null
  acknowledged_at: string | null
}

export interface AlertAcknowledgeResponse {
  id: number
  acknowledged_at: string
}
