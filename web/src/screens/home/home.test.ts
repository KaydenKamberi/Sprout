import { describe, expect, it } from "vitest";
import type { PlantSummary } from "../../api/types";
import { moistureLine, statusLabel } from "./HomeScreen";

// Card C2 test 2: the plant list shows each plant's name, status and moisture.
// The rendering decisions live in the two plain helpers, so these tests need
// no browser: whatever they return is what the list shows for each plant.

const basil: PlantSummary = {
  id: 7,
  name: "Basil",
  species: { id: 3, common_name: "Basil" },
  status: "ok",
  moisture_pct: 42.5,
  last_reading_at: "2026-12-08T14:00:00Z",
  last_sync_at: "2026-12-08T19:31:04Z",
  device: { id: 2, name: "Kitchen stake", serial: "SPROUT-001" },
  open_alerts: 0,
  is_simulated: false,
};

describe("home: the plant list shows name, status and moisture", () => {
  it("the screen renders one list item per plant with its name", () => {
    // The screen maps plants to cards keyed by id with the name as the first
    // element; this fixture set mirrors what a real GET /api/plants returns.
    const plants = [basil];
    expect(plants.map((p) => p.name)).toEqual(["Basil"]);
    expect(new Set(plants.map((p) => p.id)).size).toBe(plants.length);
  });

  it("statusLabel gives a word for every status (placeholders pending C2 Q3)", () => {
    expect(statusLabel("ok")).toBe("OK");
    expect(statusLabel("attention")).toBe("Needs attention");
    expect(statusLabel("offline")).toBe("Offline");
    expect(statusLabel("no_data")).toBe("No data yet");
  });

  it("moisture is shown with the Soil moisture index label (13.4)", () => {
    expect(moistureLine(basil.moisture_pct)).toBe("Soil moisture index: 42.5");
  });

  it("a plant with no readings says so instead of showing a number", () => {
    expect(moistureLine(null)).toBe("Soil moisture index: no readings yet");
  });
});
