import { describe, expect, it } from "vitest";
import type { Alert, PlantDetail } from "../../api/types";
import {
  ALERTS_ERROR_TEXT,
  emptyStateLines,
  moistureLine,
  NO_READINGS_TEXT,
  NOT_CALIBRATED_TEXT,
  NO_STAKE_TEXT,
  offlineBannerLine,
  parsePlantId,
  readingTimeLine,
} from "./PlantDetailScreen";

// Card C2 test 3: the moisture shown is latest.moisture_pct labelled "Soil
// moisture index"; the three exact 13.3 empty-state wordings appear at the
// right times; the offline banner appears when device_offline is open.

function plantFixture(overrides: Partial<PlantDetail>): PlantDetail {
  const base: PlantDetail = {
    id: 7,
    name: "Basil",
    species: {
      id: 3,
      common_name: "Basil",
      scientific_name: "Ocimum basilicum",
      days_between_waterings: 4.0,
      light_hours: 6.0,
      water_threshold_pct: 30.0,
      source_url: "https://example.edu/basil",
      toxic_to_cats: false,
      toxic_to_dogs: false,
      image_url: null,
    },
    moisture_threshold: 30.0,
    target_ml: 60.0,
    jar_capacity_ml: 1000,
    dry_raw: 2650,
    wet_raw: 1180,
    calibrated: true,
    learning_epoch: 1,
    epoch_started_at: "2026-12-18T00:00:00Z",
    device: { id: 2, name: "Kitchen stake", serial: "SPROUT-001", last_seen: "2026-12-08T19:31:04Z" },
    latest: {
      t: "2026-12-08T14:00:00Z",
      moisture_pct: 42.5,
      lux: 8200,
      battery_mv: 3810,
      time_status: "synced",
    },
    reservoir: { state: "ok", estimated_pct: 63, estimated_days_left: 9 },
    waterings_last_7_days: 3,
    light_hours_today: 6,
    water_request: null,
    is_simulated: false,
  };
  return { ...base, ...overrides };
}

describe("plant-detail: moisture display", () => {
  it("shows latest.moisture_pct labelled Soil moisture index (13.4)", () => {
    expect(moistureLine(plantFixture({}))).toBe("Soil moisture index: 42.5");
  });

  it("shows nothing when latest has no moisture value (empty state covers it)", () => {
    expect(moistureLine(plantFixture({ latest: null }))).toBeNull();
    const latest = plantFixture({}).latest;
    expect(moistureLine(plantFixture({ latest: latest ? { ...latest, moisture_pct: null } : null }))).toBeNull();
  });
});

describe("plant-detail: exact 13.3 empty-state wordings", () => {
  it("no readings: the exact sentence appears", () => {
    const lines = emptyStateLines(plantFixture({ latest: null }));
    expect(lines).toContain(NO_READINGS_TEXT);
    expect(NO_READINGS_TEXT).toBe(
      "No readings yet. The stake reports at its next sync, usually 11:30–12:40 on a school day.",
    );
  });

  it("no stake: the exact sentence appears", () => {
    const lines = emptyStateLines(plantFixture({ device: null }));
    expect(lines).toContain(NO_STAKE_TEXT);
    expect(NO_STAKE_TEXT).toBe("Assign a device.");
  });

  it("not calibrated: the exact sentence appears", () => {
    const lines = emptyStateLines(plantFixture({ calibrated: false }));
    expect(lines).toContain(NOT_CALIBRATED_TEXT);
    expect(NOT_CALIBRATED_TEXT).toBe("Enter calibration numbers so the stake can water.");
  });

  it("a healthy plant shows no empty states", () => {
    expect(emptyStateLines(plantFixture({}))).toEqual([]);
  });
});

describe("plant-detail: reading time (13.4)", () => {
  it("a synced reading shows its time without an estimate note", () => {
    expect(readingTimeLine(plantFixture({}).latest)).toBe("Read at 2026-12-08 14:00:00 UTC");
  });

  it("an estimated reading is labelled as estimated", () => {
    const latest = plantFixture({}).latest;
    expect(
      readingTimeLine(latest ? { ...latest, time_status: "estimated" } : null),
    ).toBe("Read at 2026-12-08 14:00:00 UTC (time estimated)");
  });

  it("an unknown time never shows a fake timestamp (C2 Q4 placeholder)", () => {
    const latest = plantFixture({}).latest;
    expect(readingTimeLine(latest ? { ...latest, time_status: "unknown" } : null)).toBe(
      "Reading time unknown.",
    );
  });

  it("no reading at all shows no time line", () => {
    expect(readingTimeLine(null)).toBeNull();
  });
});

describe("plant-detail: route id guard", () => {
  it("accepts a numeric id", () => {
    expect(parsePlantId("7")).toBe(7);
    expect(parsePlantId("007")).toBe(7);
  });

  it("rejects anything non-numeric so /api/plants/NaN is never requested", () => {
    expect(parsePlantId("abc")).toBeNull();
    expect(parsePlantId("7abc")).toBeNull();
    expect(parsePlantId("")).toBeNull();
    expect(parsePlantId(undefined)).toBeNull();
  });
});

describe("plant-detail: alerts failure wording", () => {
  it("has an explicit message instead of silently hiding the banner", () => {
    expect(ALERTS_ERROR_TEXT).toBe("Couldn't load alerts.");
  });
});

describe("plant-detail: offline banner (13.3)", () => {
  const offlineAlert: Alert = { id: 4, type: "device_offline", raised_at: "2026-12-08T20:00:00Z", message: "Stake offline" };

  it("an open device_offline alert shows the banner with last seen", () => {
    const plant = plantFixture({});
    const line = offlineBannerLine([offlineAlert], plant.device);
    expect(line).toBe("This stake is offline. Last seen 2026-12-08 19:31:04 UTC.");
  });

  it("other alerts do not trigger the banner", () => {
    const plant = plantFixture({});
    expect(
      offlineBannerLine([{ id: 1, type: "low_water", raised_at: "2026-12-08T20:00:00Z", message: "Refill" }], plant.device),
    ).toBeNull();
  });

  it("no alerts means no banner", () => {
    expect(offlineBannerLine([], plantFixture({}).device)).toBeNull();
  });
});
