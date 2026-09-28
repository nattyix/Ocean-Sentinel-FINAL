/** Types mirroring backend/app/schemas/prediction.py */

export interface FeatureContribution {
  feature: string
  value: number
  contribution: number
}

interface PredictionBase {
  confidence: number
  processingTimeMs: number
  modelVersion: string
  isPreliminary: boolean
  preliminaryNote: string
}

export interface WavePredictionRequest {
  wave_height_m: number
  dominant_wave_period_s: number
  wind_speed_mps: number
  atmospheric_pressure_hpa: number
  wave_height_rolling_mean_m: number
  wave_height_rolling_std_m: number
  wave_energy: number
  pressure_trend_hpa_per_hr: number
  wind_trend_mps_per_hr: number
}

export interface WavePredictionResponse extends PredictionBase {
  isAnomaly: boolean
  anomalyScore: number
  topContributingFeatures: FeatureContribution[]
}

export interface WaveLivePredictionResponse extends WavePredictionResponse {
  stationCode: string
  stationName: string
  source: string
  observationTimestamp: string
  dataAgeSeconds: number
  dataStatus: 'fresh' | 'stale'
  freshnessThresholdSeconds: number
}

export interface GeomagneticPredictionRequest {
  magnetic_intensity_nt: number
  magnetic_x_nt: number
  magnetic_y_nt: number
  magnetic_z_nt: number
  magnetic_change_nt: number
  magnetic_rate_nt_per_min: number
  intensity_rolling_mean_nt: number
  intensity_rolling_std_nt: number
  intensity_deviation_from_rolling_mean_nt: number
}

export interface GeomagneticPredictionResponse extends PredictionBase {
  riskTier: 'normal' | 'warning' | 'critical'
  anomalyScore: number
  topContributingFeatures: FeatureContribution[]
}

export interface CommunicationPredictionRequest {
  latency_ms: number
  packet_loss_pct: number
  signal_strength_dbm: number
  dropout_duration_s: number
  reliability_score: number
  rolling_dropout_rate: number
}

export interface CommunicationPredictionResponse extends PredictionBase {
  healthScore: number
  failureProbability: number
  isAnomaly: boolean
  topContributingFeatures: FeatureContribution[]
}

export interface CVPredictionResponse extends PredictionBase {
  predictedClass: string
  probabilityDistribution: Record<string, number>
  gradcamHeatmapBase64: string
}

export interface EngineInsight {
  trained: boolean
  version?: string
  trained_at?: string
  model_class?: string
  is_preliminary?: boolean
  preliminary_note?: string
  report?: {
    model_comparison?: Record<
      string,
      { precision: number; recall: number; f1: number; roc_auc: number | null }
    >
    best_model?: string
    train_loss_curve?: number[]
    val_accuracy_curve?: number[]
    test_metrics?: {
      accuracy: number
      precision_macro: number
      recall_macro: number
      f1_macro: number
      roc_auc_macro: number | null
    }
    confusion_matrix?: number[][]
    class_names?: string[]
    ground_truth_method?: string
    is_preliminary?: boolean
  }
}

export interface ModelInsights {
  wave: EngineInsight
  geomagnetic: EngineInsight
  communication: EngineInsight
  cv: EngineInsight
}
