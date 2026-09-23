/** Types mirroring backend/app/schemas/fusion.py */

export type MaritimeRisk = 'SAFE' | 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL'
export type ModuleName = 'wave' | 'cv' | 'geomagnetic' | 'communication'

export interface ModuleDetail {
  module: ModuleName
  risk_score: number | null
  confidence: number | null
  available: boolean
  unavailable_reason: string | null
  is_preliminary: boolean
  raw_summary: string
}

export interface FusionConsistency {
  consistencyScore: number
  consistencyLevel: 'HIGH' | 'MODERATE' | 'LOW' | 'INSUFFICIENT_DATA'
  availableModules: ModuleName[]
  riskScores: Partial<Record<ModuleName, number>>
  highestRiskModule: ModuleName | null
  lowestRiskModule: ModuleName | null
  riskScoreRange: number
  standardDeviation: number
  disagreementModules: ModuleName[]
}

export interface RiskTimelinePoint {
  horizon: 'current' | '30min' | '1h' | '6h' | '24h'
  risk_score: number
  risk_tier: MaritimeRisk
  confidence: number
}

export interface Recommendation {
  action: string
  linked_evidence: string[]
  priority: 'info' | 'advisory' | 'urgent'
}

export interface FusionResult {
  overallRisk: MaritimeRisk
  overallConfidence: number
  riskScore: number
  riskTrend: 'improving' | 'stable' | 'worsening'
  contributingFactors: Record<string, number>
  reasoning: string[]
  recommendations: Recommendation[]
  affectedModules: ModuleName[]
  moduleDetails: ModuleDetail[]
  consistency: FusionConsistency
  riskTimeline: RiskTimelinePoint[]
  predictionTimestamp: string
  fusionLatencyMs: number
  fusionStrategy: string
}

export interface FusionPredictRequest {
  wave?: Record<string, number> | null
  geomagnetic?: Record<string, number> | null
  communication?: Record<string, number> | null
  cv_image_base64?: string | null
}