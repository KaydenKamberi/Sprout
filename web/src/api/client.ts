// The only door between screens and data. Screens import from this file only —
// never from the mock JSON files directly. In C1 every function returns mock data;
// in C2 the bodies switch to real fetch() calls and no screen changes.
import type {
  Account,
  Alert,
  Device,
  Diagnosis,
  PlantDetail,
  PlantEventsResponse,
  PlantModel,
  PlantReadingsResponse,
  PlantSummary,
  SpeciesSearchItem,
  WaterRequest,
} from "./types";
import me from "./mock/me.json";
import plants from "./mock/plants.json";
import plant from "./mock/plant.json";
// Simulator exports from B2 (task card C1, item 2): the chart reads these.
// Never edit them by hand; re-run the export instead (tools/simulate/README.md).
// The hand-made readings.json/events.json stay in the repo as fallback data.
import simReadings from "./mock/sim-001-readings.json";
import simEvents from "./mock/sim-001-events.json";
import model from "./mock/model.json";
import waterRequest from "./mock/water-request.json";
import alerts from "./mock/alerts.json";
import species from "./mock/species.json";
import devices from "./mock/devices.json";

// --- Account (spec 8.6) ---
export function getMe(): Promise<Account> {
  return Promise.resolve(me as unknown as Account);
}

// --- Plants ---
export function getPlants(): Promise<PlantSummary[]> {
  return Promise.resolve(plants as unknown as PlantSummary[]);
}

export function getPlant(_plantId: number): Promise<PlantDetail> {
  return Promise.resolve(plant as unknown as PlantDetail);
}

// --- Readings and events (spec 13.2; days 1-90) ---
// Chart data: the B2 simulator export (SIM-001). The hand-made readings.json /
// events.json remain in mock/ as fallback; note the sim export is plant_id 1
// while the rest of the mock story is Basil (plant_id 7).
export function getPlantReadings(_plantId: number, _days: number): Promise<PlantReadingsResponse> {
  return Promise.resolve(simReadings as unknown as PlantReadingsResponse);
}

export function getPlantEvents(_plantId: number, _days: number): Promise<PlantEventsResponse> {
  return Promise.resolve(simEvents as unknown as PlantEventsResponse);
}

// --- Learning model ---
export function getPlantModel(_plantId: number): Promise<PlantModel> {
  return Promise.resolve(model as unknown as PlantModel);
}

// --- Water requests and alerts ---
export function getPlantWaterRequest(_plantId: number): Promise<WaterRequest | null> {
  return Promise.resolve(waterRequest as unknown as WaterRequest | null);
}

export function getPlantAlerts(_plantId: number): Promise<Alert[]> {
  return Promise.resolve(alerts as unknown as Alert[]);
}

// No diagnoses mock yet; the diagnoses screen shows the empty state.
export function getPlantDiagnoses(_plantId: number): Promise<Diagnosis[]> {
  return Promise.resolve([]);
}

// --- Species search (spec 8.4: GET /api/species?q=...) ---
export function getSpecies(_query: string): Promise<SpeciesSearchItem[]> {
  return Promise.resolve(species as unknown as SpeciesSearchItem[]);
}

// --- Devices ---
export function getDevices(): Promise<Device[]> {
  return Promise.resolve(devices as unknown as Device[]);
}
