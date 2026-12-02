import { describe, expect, it } from "vitest";
import { screenRoutes } from "./routes";

// The route table is the C1 card's answer to "which URL shows which screen".
// Freezing it here keeps the paths from drifting while screens get built.
describe("routes", () => {
  it("matches the C1 card route table exactly", () => {
    expect(screenRoutes.map((r) => r.path)).toEqual([
      "/",
      "/login",
      "/signup",
      "/plants/new",
      "/plants/:plantId",
      "/plants/:plantId/diagnoses",
      "/plants/:plantId/history",
      "/devices/add",
      "/devices",
      "/account",
      "/help",
    ]);
  });

  it("names every screen with a Screen suffix", () => {
    for (const r of screenRoutes) {
      expect(r.screen.endsWith("Screen")).toBe(true);
    }
  });
});
