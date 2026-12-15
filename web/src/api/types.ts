// Every API response type from spec section 13.2 lives in this one file (spec 10.9).
// It is shared by Frontend and Design: change it only through a pull request the other person reviews.
// Field names must match spec sections 8 and 13.2 exactly.
//
// Spec 13.2 conventions: JSON only; times are UTC ISO-8601 ending in Z; units are
// percent, millivolts, lux, millilitres and hours. Nullable fields are `| null`.

export type IsoDateTime = string;

export type TimeStatus = "synced" | "estimated" | "unknown";

// Spec 10.6: one shape for every error to the dashboard.
export interface ApiError {
  error: {
    code: string;
    message: string;
  };
}

// --- Accounts (spec 8.6, 13.2) ---

export interface Account {
  id: number;
  email: string;
  timezone: string;
}

export interface RegisterBody {
  email: string;
  password: string;
  timezone: string;
}

export interface LoginBody {
  email: string;
  password: string;
}

// --- Species (spec 13.2) ---

export interface SpeciesSummary {
  id: number;
  common_name: string;
}

export interface Species {
  id: number;
  common_name: string;
  scientific_name: string;
  days_between_waterings: number;
  light_hours: number;
  water_threshold_pct: number;
  source_url: string;
  toxic_to_cats: boolean;
  toxic_to_dogs: boolean;
  image_url: string | null;
}

export interface SpeciesSearchItem {
  id: number;
  common_name: string;
  scientific_name: string;
}

// --- Plants (spec 13.2) ---

export type PlantStatus = "ok" | "attention" | "offline" | "no_data";

export interface DeviceSummary {
  id: number;
  name: string;
  serial: string;
}

export interface PlantSummary {
  id: number;
  name: string;
  species: SpeciesSummary;
  status: PlantStatus;
  moisture_pct: number | null;
  last_reading_at: IsoDateTime | null;
  last_sync_at: IsoDateTime | null;
  device: DeviceSummary | null;
  open_alerts: number;
  is_simulated: boolean;
}

export type ReservoirState = "ok" | "refill" | "unknown";

export interface Reservoir {
  state: ReservoirState;
  estimated_pct: number | null;
  estimated_days_left: number | null;
}

export type WaterRequestState = "pending" | "sent" | "delivered" | "refused" | "expired";

export interface WaterRequest {
  id: number;
  state: WaterRequestState;
  requested_at: IsoDateTime;
  sent_at: IsoDateTime | null;
  resolved_at: IsoDateTime | null;
}

export interface DeviceWithLastSeen {
  id: number;
  name: string | null;
  serial: string;
  last_seen: IsoDateTime | null;
}

export interface LatestReading {
  t: IsoDateTime;
  moisture_pct: number | null;
  lux: number | null;
  battery_mv: number;
  time_status: TimeStatus;
}

export interface PlantDetail {
  id: number;
  name: string;
  species: Species;
  moisture_threshold: number;
  target_ml: number;
  jar_capacity_ml: number;
  dry_raw: number | null;
  wet_raw: number | null;
  calibrated: boolean;
  learning_epoch: number;
  epoch_started_at: IsoDateTime;
  device: DeviceWithLastSeen | null;
  latest: LatestReading | null;
  reservoir: Reservoir;
  waterings_last_7_days: number;
  light_hours_today: number;
  water_request: WaterRequest | null;
  is_simulated: boolean;
}

// --- Readings and events (spec 13.2) ---

export interface PlantReading {
  t: IsoDateTime;
  moisture_pct: number | null;
  lux: number | null;
  battery_mv: number;
  time_status: TimeStatus;
}

export interface ReadingGap {
  start: IsoDateTime;
  end: IsoDateTime;
  reason: string;
}

export interface PlantReadingsResponse {
  plant_id: number;
  readings: PlantReading[];
  gaps: ReadingGap[];
}

export type WateringTrigger = "auto" | "manual" | "test";

export type Delivery = "ok" | "failed" | "refused" | "unchecked";

export interface WateringEvent {
  t: IsoDateTime;
  trigger: WateringTrigger;
  duration_ms: number;
  volume_ml: number | null;
  delivery: Delivery;
  moisture_before: number | null;
}

export interface PlantEventsResponse {
  plant_id: number;
  events: WateringEvent[];
}

// --- The learning model (spec 13.2; models table in section 9) ---

export type ModelType = "mean_interval" | "regression";

export interface ModelFit {
  intercept: number | null;
  light_coef: number | null;
  r2: number | null;
  fitted_at: IsoDateTime;
}

export interface ModelHistoryItem {
  fitted_at: IsoDateTime;
  model_type: ModelType;
  cycle_count: number;
  in_use: boolean;
  r2: number | null;
  mae_learned_h: number | null;
  mae_species_h: number | null;
}

export interface PlantModel {
  epoch: number;
  cycle_count: number;
  cycles_needed: number;
  species_interval_h: number;
  learned_interval_h: number | null;
  effective_interval_h: number | null;
  model_type: ModelType;
  fit: ModelFit | null;
  history: ModelHistoryItem[];
}

// --- Alerts (spec 10.4, 13.2; alerts table in section 9) ---

export type AlertType =
  | "low_water"
  | "low_battery"
  | "low_light"
  | "device_offline"
  | "failed_delivery"
  | "pump_shortfall";

export interface Alert {
  id: number;
  type: AlertType;
  raised_at: IsoDateTime;
  message: string;
}

export interface DismissResult {
  dismissed: boolean;
}

// --- Devices (spec 8.4, 8.5, 13.2) ---

export interface Device {
  id: number;
  name: string | null;
  serial: string;
  plant_id: number | null;
  firmware_version: string;
  last_seen: IsoDateTime | null;
  retired: boolean;
  latest_moisture_raw: number | null;
  latest_raw_at: IsoDateTime | null;
}

export interface ClaimBody {
  code: string;
}

export interface PatchDeviceBody {
  name?: string;
  plant_id?: number | null;
  retired?: boolean;
  sensor_replaced?: boolean;
}

// --- Plant actions (spec 13.2) ---

export interface CreatePlantBody {
  name: string;
  species_id: number;
  device_id?: number | null;
  dry_raw: number;
  wet_raw: number;
  target_ml: number;
  jar_capacity_ml: number;
}

export interface PatchPlantBody {
  name?: string;
  target_ml?: number;
  jar_capacity_ml?: number;
  dry_raw?: number;
  wet_raw?: number;
}

export type ResetLearningReason = "repot" | "moved" | "soil_change" | "other";

export interface ResetLearningBody {
  dry_raw: number;
  wet_raw: number;
  reason: ResetLearningReason;
}

export interface RefillResult {
  ml_since_refill: number;
}

export interface ResetLearningResult {
  learning_epoch: number;
  epoch_started_at: IsoDateTime;
}

// --- Photo diagnosis (spec 12, 13.2) ---

export type DiagnosisCondition =
  | "healthy"
  | "underwatered"
  | "overwatered_or_root_rot"
  | "nutrient_deficiency"
  | "too_much_light"
  | "too_little_light"
  | "pests"
  | "fungal_or_leaf_spot"
  | "not_a_plant"
  | "unclear";

export interface Diagnosis {
  id: number;
  created_at: IsoDateTime;
  condition: DiagnosisCondition;
  headline: string;
  observation: string;
  check_yourself: string;
  search_term: string;
  advice: string;
  thumbnail_url: string;
}
