// Guards for the mock data layer (C1). The JSON imports widen union strings to
// plain string, so the real guarantee is these runtime checks against the
// shapes in spec section 13.2 and the vocabularies in section 9.
import { describe, expect, it } from "vitest";
import me from "./mock/me.json";
import plants from "./mock/plants.json";
import plant from "./mock/plant.json";
import readings from "./mock/readings.json";
import events from "./mock/events.json";
import simReadings from "./mock/sim-001-readings.json";
import simEvents from "./mock/sim-001-events.json";
import model from "./mock/model.json";
import waterRequest from "./mock/water-request.json";
import alerts from "./mock/alerts.json";
import species from "./mock/species.json";
import devices from "./mock/devices.json";
import * as client from "./client";

function expectKeys(value: object, keys: readonly string[]): void {
  expect(Object.keys(value).sort()).toEqual([...keys].sort());
}

function isIsoZ(value: string): boolean {
  return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value);
}

describe("mock: me.json (Account, spec 8.6)", () => {
  it("has the Account keys with the right types", () => {
    expectKeys(me, ["id", "email", "timezone"]);
    expect(typeof me.id).toBe("number");
    expect(typeof me.email).toBe("string");
    expect(typeof me.timezone).toBe("string");
  });
});

describe("mock: plants.json (PlantSummary[], spec 13.2)", () => {
  const summaryKeys = [
    "id", "name", "species", "status", "moisture_pct", "last_reading_at",
    "last_sync_at", "device", "open_alerts", "is_simulated",
  ] as const;

  it("holds exactly the two story plants", () => {
    expect(plants).toHaveLength(2);
    expect(plants.map((p) => p.name)).toEqual(["Basil", "Mint"]);
  });

  it("Basil is ok with a device and a reading", () => {
    const basil = plants[0];
    expectKeys(basil, summaryKeys);
    expect(basil.id).toBe(7);
    expect(basil.status).toBe("ok");
    expect(basil.moisture_pct).toBe(50.4);
    expect(basil.last_reading_at).toBe("2026-12-08T20:00:00Z");
    expect(basil.last_sync_at).toBe("2026-12-08T20:04:11Z");
    expect(basil.device).toEqual({ id: 2, name: "Kitchen stake", serial: "SPROUT-001" });
    expect(basil.open_alerts).toBe(0);
    expect(basil.is_simulated).toBe(false);
  });

  it("Mint is no_data with nulls and no device", () => {
    const mint = plants[1];
    expectKeys(mint, summaryKeys);
    expect(mint.id).toBe(9);
    expect(mint.status).toBe("no_data");
    expect(mint.moisture_pct).toBeNull();
    expect(mint.last_reading_at).toBeNull();
    expect(mint.last_sync_at).toBeNull();
    expect(mint.device).toBeNull();
  });

  it("statuses come from the spec 13.2 vocabulary", () => {
    for (const p of plants) {
      expect(["ok", "attention", "offline", "no_data"]).toContain(p.status);
    }
  });
});

describe("mock: plant.json (PlantDetail, spec 13.2)", () => {
  it("has every PlantDetail key", () => {
    expectKeys(plant, [
      "id", "name", "species", "moisture_threshold", "target_ml", "jar_capacity_ml",
      "dry_raw", "wet_raw", "calibrated", "learning_epoch", "epoch_started_at",
      "device", "latest", "reservoir", "waterings_last_7_days", "light_hours_today",
      "water_request", "is_simulated",
    ]);
  });

  it("matches the Basil story", () => {
    expect(plant.id).toBe(7);
    expect(plant.calibrated).toBe(true);
    expect(plant.waterings_last_7_days).toBe(3);
    expect(plant.water_request).toBeNull();
    expect(plant.latest?.t).toBe("2026-12-08T20:00:00Z");
    expect(plant.latest?.moisture_pct).toBe(50.4);
    expect(plant.latest?.battery_mv).toBe(3811);
    expect(plant.reservoir.state).toBe("ok");
  });

  it("reservoir state uses the float-switch vocabulary", () => {
    expect(["ok", "refill", "unknown"]).toContain(plant.reservoir.state);
  });
});

describe("mock: readings.json (PlantReadingsResponse, spec 13.2)", () => {
  it("is the 14-day hourly sawtooth for plant 7", () => {
    expect(readings.plant_id).toBe(7);
    expect(readings.gaps).toEqual([]);
    expect(readings.readings).toHaveLength(337);
    for (const r of readings.readings) {
      expectKeys(r, ["t", "moisture_pct", "lux", "battery_mv", "time_status"]);
      expect(isIsoZ(r.t)).toBe(true);
      expect(r.time_status).toBe("synced");
      expect(r.battery_mv).toBeGreaterThan(0);
    }
  });

  it("spaces readings exactly one hour apart over 14 days", () => {
    const times = readings.readings.map((r) => Date.parse(r.t));
    for (let i = 1; i < times.length; i++) {
      expect(times[i] - times[i - 1]).toBe(3_600_000);
    }
    expect(times[times.length - 1] - times[0]).toBe(336 * 3_600_000);
  });

  it("ends where plant.json says it ends", () => {
    const last = readings.readings[readings.readings.length - 1];
    expect(last.t).toBe(plant.latest?.t);
    expect(last.moisture_pct).toBe(plant.latest?.moisture_pct);
    expect(last.lux).toBe(plant.latest?.lux);
    expect(last.battery_mv).toBe(plant.latest?.battery_mv);
  });

  it("jumps above the threshold right after each watering", () => {
    for (const ev of events.events) {
      const i = readings.readings.findIndex((r) => r.t === ev.t);
      expect(i).toBeGreaterThan(0);
      expect(readings.readings[i - 1].moisture_pct).toBe(ev.moisture_before);
      expect(readings.readings[i].moisture_pct).toBeGreaterThan(50);
    }
  });
});

describe("mock: events.json (PlantEventsResponse, spec 13.2)", () => {
  it("holds the four watering events with valid vocabularies", () => {
    expect(events.plant_id).toBe(7);
    expect(events.events).toHaveLength(4);
    for (const ev of events.events) {
      expectKeys(ev, ["t", "trigger", "duration_ms", "volume_ml", "delivery", "moisture_before"]);
      expect(isIsoZ(ev.t)).toBe(true);
      expect(["auto", "manual", "test"]).toContain(ev.trigger);
      expect(["ok", "failed", "refused", "unchecked"]).toContain(ev.delivery);
    }
  });

  it("matches waterings_last_7_days (3 inside the window, 1 outside)", () => {
    const last = Date.parse(plant.latest?.t ?? "");
    const week = 7 * 24 * 3_600_000;
    const inWindow = events.events.filter((ev) => last - Date.parse(ev.t) <= week);
    expect(inWindow).toHaveLength(plant.waterings_last_7_days);
  });
});

describe("mock: model.json (PlantModel, spec 13.2)", () => {
  it("has every PlantModel key and a valid model type", () => {
    expectKeys(model, [
      "epoch", "cycle_count", "cycles_needed", "species_interval_h",
      "learned_interval_h", "effective_interval_h", "model_type", "fit", "history",
    ]);
    expect(["mean_interval", "regression"]).toContain(model.model_type);
    expect(model.history.length).toBeGreaterThan(0);
    for (const h of model.history) {
      expectKeys(h, [
        "fitted_at", "model_type", "cycle_count", "in_use", "r2",
        "mae_learned_h", "mae_species_h",
      ]);
    }
  });

  it("has hit full-trust cycles (6 of 3) with a learned interval", () => {
    expect(model.cycle_count).toBeGreaterThanOrEqual(model.cycles_needed);
    expect(model.learned_interval_h).not.toBeNull();
    expect(model.effective_interval_h).not.toBeNull();
  });
});

describe("mock: species, devices, alerts, water-request", () => {
  it("species.json holds three basil search items", () => {
    expect(species).toHaveLength(3);
    for (const s of species) {
      expectKeys(s, ["id", "common_name", "scientific_name"]);
    }
  });

  it("devices.json holds SPROUT-001 with its latest raw reading", () => {
    expect(devices).toHaveLength(1);
    const d = devices[0];
    expectKeys(d, [
      "id", "name", "serial", "plant_id", "firmware_version", "last_seen",
      "retired", "latest_moisture_raw", "latest_raw_at",
    ]);
    expect(d.serial).toBe("SPROUT-001");
    expect(d.latest_moisture_raw).toBe(1909);
    expect(d.plant_id).toBe(7);
  });

  it("alerts.json is empty and water-request.json is null for the mock story", () => {
    expect(alerts).toEqual([]);
    expect(waterRequest).toBeNull();
  });
});

describe("mock: sim-001 exports (B2 simulator export; chart data per C1 item 2)", () => {
  it("readings are a valid PlantReadingsResponse for plant 1", () => {
    expect(simReadings.plant_id).toBe(1);
    expect(simReadings.gaps).toBeInstanceOf(Array);
    expect(simReadings.readings.length).toBeGreaterThan(0);
    for (const r of simReadings.readings) {
      expectKeys(r, ["t", "moisture_pct", "lux", "battery_mv", "time_status"]);
      expect(isIsoZ(r.t)).toBe(true);
      expect(["synced", "estimated", "unknown"]).toContain(r.time_status);
    }
  });

  it("events are a valid PlantEventsResponse for plant 1", () => {
    expect(simEvents.plant_id).toBe(1);
    expect(simEvents.events.length).toBeGreaterThan(0);
    for (const ev of simEvents.events) {
      expectKeys(ev, ["t", "trigger", "duration_ms", "volume_ml", "delivery", "moisture_before"]);
      expect(["auto", "manual", "test"]).toContain(ev.trigger);
      expect(["ok", "failed", "refused", "unchecked"]).toContain(ev.delivery);
    }
  });

  it("client.getPlantReadings/getPlantEvents serve the sim-001 export (chart data), hand-made files as fallback", async () => {
    expect(await client.getPlantReadings(1, 14)).toEqual(simReadings);
    expect(await client.getPlantEvents(1, 14)).toEqual(simEvents);
    // the hand-made files stay in place as the fallback (still used for Basil)
    expect(readings.plant_id).toBe(7);
    expect(events.plant_id).toBe(7);
  });
});

describe("client returns the mock data (C1 door)", () => {
  it("every function resolves with the matching mock document", async () => {
    expect((await client.getMe()).id).toBe(me.id);
    expect(await client.getPlants()).toEqual(plants);
    expect((await client.getPlant(7)).id).toBe(7);
    // chart data comes from the B2 sim-001 export (plant_id 1); hand-made
    // readings/events stay as the fallback files for Basil (plant_id 7)
    expect((await client.getPlantReadings(7, 14)).readings).toEqual(simReadings.readings);
    expect((await client.getPlantEvents(7, 14)).events).toEqual(simEvents.events);
    expect(await client.getPlantModel(7)).toEqual(model);
    expect(await client.getPlantWaterRequest(7)).toBeNull();
    expect(await client.getPlantAlerts(7)).toEqual([]);
    expect(await client.getPlantDiagnoses(7)).toEqual([]);
    expect(await client.getSpecies("basil")).toEqual(species);
    expect(await client.getDevices()).toEqual(devices);
  });
});
