// The only door between screens and data. Screens import from this file only —
// never from the mock JSON files directly.
//
// C2 (task card C2): every function does a real GET to the same endpoint it
// served mocks for in C1. Mock mode stays available for tests and for working
// without a server (card section 4.1): until B16's live server is reachable the
// default is mocks; set VITE_USE_MOCKS=0 (or flip the default below) to read
// the real API. This card reads only (GET) — write endpoints arrive later.
import type {
  Account,
  ApiError,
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

// --- Mock mode (card section 4.1: keep a way to use the mock files) ---
let mockMode = import.meta.env.VITE_USE_MOCKS !== "0";
export function setMockMode(on: boolean): void {
  mockMode = on;
}

// --- The one real-request helper every function goes through ---
// Success: returns the parsed JSON body (the caller's 13.2 type).
// Failure: every error comes back as the exact 10.6 shape
// ({ error: { code, message } }), thrown so hooks and screens can show it.
async function request<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: { Accept: "application/json" } });
  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      body = null; // non-JSON error body (proxy page, empty body, ...)
    }
    const apiError = body as ApiError | null;
    if (apiError && typeof apiError === "object" && "error" in apiError) {
      throw apiError;
    }
    // Server answered but not in the 10.6 shape: wrap it so callers can
    // always handle one error shape.
    const wrapped: ApiError = {
      error: { code: "unknown", message: `Request failed with status ${res.status}` },
    };
    throw wrapped;
  }
  return (await res.json()) as T;
}

// Reads a human-readable message out of anything thrown — a 10.6 ApiError,
// a network Error, or anything else — so screens show one style of message.
export function errorMessage(e: unknown): string {
  const apiError = e as ApiError | undefined;
  if (apiError && typeof apiError === "object" && "error" in apiError) {
    return apiError.error.message;
  }
  if (e instanceof Error) return e.message;
  return "Something went wrong.";
}

// --- Account (spec 8.6) ---
export async function getMe(): Promise<Account> {
  if (mockMode) return me as unknown as Account;
  return request<Account>("/api/me");
}

// --- Plants ---
export async function getPlants(): Promise<PlantSummary[]> {
  if (mockMode) return plants as unknown as PlantSummary[];
  return request<PlantSummary[]>("/api/plants");
}

export async function getPlant(plantId: number): Promise<PlantDetail> {
  if (mockMode) return plant as unknown as PlantDetail;
  return request<PlantDetail>(`/api/plants/${plantId}`);
}

// --- Readings and events (spec 13.2; days 1-90) ---
// Chart data: in mock mode this is the B2 simulator export (SIM-001). The
// hand-made readings.json/events.json remain as fallback files; note the sim
// export is plant_id 1 while the rest of the mock story is Basil (plant_id 7).
export async function getPlantReadings(plantId: number, days: number): Promise<PlantReadingsResponse> {
  if (mockMode) return simReadings as unknown as PlantReadingsResponse;
  return request<PlantReadingsResponse>(`/api/plants/${plantId}/readings?days=${days}`);
}

export async function getPlantEvents(plantId: number, days: number): Promise<PlantEventsResponse> {
  if (mockMode) return simEvents as unknown as PlantEventsResponse;
  return request<PlantEventsResponse>(`/api/plants/${plantId}/events?days=${days}`);
}

// --- Learning model ---
export async function getPlantModel(plantId: number): Promise<PlantModel> {
  if (mockMode) return model as unknown as PlantModel;
  return request<PlantModel>(`/api/plants/${plantId}/model`);
}

// --- Water requests and alerts ---
export async function getPlantWaterRequest(plantId: number): Promise<WaterRequest | null> {
  if (mockMode) return waterRequest as unknown as WaterRequest | null;
  return request<WaterRequest | null>(`/api/plants/${plantId}/water-requests`);
}

export async function getPlantAlerts(plantId: number): Promise<Alert[]> {
  if (mockMode) return alerts as unknown as Alert[];
  return request<Alert[]>(`/api/plants/${plantId}/alerts`);
}

// No diagnoses mock yet; the diagnoses screen shows the empty state.
export async function getPlantDiagnoses(plantId: number): Promise<Diagnosis[]> {
  if (mockMode) return [];
  return request<Diagnosis[]>(`/api/plants/${plantId}/diagnoses`);
}

// --- Species search (spec 8.4: GET /api/species?q=...) ---
export async function getSpecies(query: string): Promise<SpeciesSearchItem[]> {
  if (mockMode) return species as unknown as SpeciesSearchItem[];
  return request<SpeciesSearchItem[]>(`/api/species?q=${encodeURIComponent(query)}`);
}

// --- Devices ---
export async function getDevices(): Promise<Device[]> {
  if (mockMode) return devices as unknown as Device[];
  return request<Device[]>("/api/devices");
}
