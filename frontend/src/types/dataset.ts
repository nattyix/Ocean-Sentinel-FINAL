/**
 * Types mirroring the Sprint 2 data-pipeline API responses
 * (see backend/app/schemas/{wave,geomagnetic,communication,image,dataset}.py).
 */

export interface Page<T> {
  items: T[]
  page: number
  pageSize: number
  total: number
}

export interface WaveMeasurement {
  id: number
  station_id: number
  timestamp: string
  wave_height_m: number | null
  dominant_wave_period_s: number | null
  wind_speed_mps: number | null
  wind_direction_deg: number | null
  water_temp_c: number | null
  air_temp_c: number | null
  atmospheric_pressure_hpa: number | null
  current_speed_mps: number | null
  source: string
  is_fixture: boolean
}

export interface GeomagneticMeasurement {
  id: number
  station_id: number
  timestamp: string
  latitude: number
  longitude: number
  magnetic_intensity_nt: number
  magnetic_anomaly_nt: number
  kp_index: number | null
  dst_index: number | null
  source: string
  is_fixture: boolean
}

export interface CommunicationEvent {
  id: number
  station_id: number
  timestamp: string
  latency_ms: number
  packet_loss_pct: number
  signal_strength_dbm: number
  satellite_link_up: boolean
  dropout_duration_s: number
  is_simulated: boolean
  injected_anomaly_type: string | null
}

export type DatasetSplit = 'train' | 'validation' | 'test'
export type SeaStateLabel = 'calm' | 'moderate' | 'rough' | 'severe' | 'extreme'

export interface OceanImage {
  id: number
  station_id: number | null
  file_path: string
  captured_at: string
  split: DatasetSplit
  label: SeaStateLabel
  source: string
  is_augmented: boolean
  width_px: number | null
  height_px: number | null
  latitude: number | null
  longitude: number | null
}

export interface DatasetSummary {
  pillar: string
  rowCount: number
  fixtureRowCount: number
  earliestTimestamp: string | null
  latestTimestamp: string | null
  stationCount: number
}

export interface DatasetsStatus {
  wave: DatasetSummary
  geomagnetic: DatasetSummary
  communication: DatasetSummary
  images: DatasetSummary
  generatedAt: string
}

export interface QualityCheckResult {
  checkName: string
  passed: boolean
  detail: string
}

export interface DataQualityReport {
  pillar: string
  checks: QualityCheckResult[]
  allPassed: boolean
  generatedAt: string
}
