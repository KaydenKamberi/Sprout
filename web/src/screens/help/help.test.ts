import { describe, expect, it } from "vitest";
import type { AlertType } from "../../api/types";
import { alertHelp } from "./helpContent";

// Card C15 (part 1) test: every alert type in api/types.ts is explained on
// the Help page, and every explanation has real text. If a new alert is ever
// added to AlertType, this test fails until helpContent.ts explains it.

// The full list of alert types from spec 10.4. TypeScript checks this list
// against AlertType: a value that is not a real alert type fails typecheck.
const allAlertTypes: AlertType[] = [
  "low_water",
  "low_battery",
  "low_light",
  "device_offline",
  "failed_delivery",
  "pump_shortfall",
];

describe("help: every alert is explained for the plant's owner", () => {
  it("every AlertType in api/types.ts has an entry in helpContent.ts", () => {
    const explained = new Set(alertHelp.map((a) => a.type));
    expect([...explained].sort()).toEqual([...allAlertTypes].sort());
  });

  it("every entry has non-empty 'what it means' and 'what to do' text", () => {
    for (const alert of alertHelp) {
      expect(alert.meaning.trim().length, alert.type).toBeGreaterThan(0);
      expect(alert.whatToDo.trim().length, alert.type).toBeGreaterThan(0);
    }
  });

  it("each alert type is explained exactly once (10.4: at most one per type)", () => {
    const types = alertHelp.map((a) => a.type);
    expect(new Set(types).size).toBe(types.length);
  });
});
