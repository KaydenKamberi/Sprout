import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiError } from "./types";
import * as client from "./client";

// Card C2 test 1: with a fake fetch, each function calls the right path and
// returns the parsed body, and an error response becomes the 10.6 error shape.
// No browser, no server — fetch is a stub that records the URL it was given.

function stubFetch(body: unknown, ok = true, status = 200): string[] {
  const calls: string[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL): Promise<Response> => {
    const url = typeof input === "string" ? input : input.toString();
    calls.push(url);
    return { ok, status, json: async () => body } as unknown as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

const errBody: ApiError = { error: { code: "not_found", message: "Plant not found" } };

beforeEach(() => {
  client.setMockMode(false); // exercise the real-fetch path
});

afterEach(() => {
  client.setMockMode(true); // leave mock mode on for the other suites
  vi.unstubAllGlobals();
});

describe("client: real mode hits the right endpoints (spec 13.2)", () => {
  it("calls each GET path and returns the parsed body", async () => {
    const sample = { ok: true };

    const cases: Array<[() => Promise<unknown>, string]> = [
      [() => client.getMe(), "/api/me"],
      [() => client.getPlants(), "/api/plants"],
      [() => client.getPlant(7), "/api/plants/7"],
      [() => client.getPlantReadings(7, 14), "/api/plants/7/readings?days=14"],
      [() => client.getPlantEvents(7, 14), "/api/plants/7/events?days=14"],
      [() => client.getPlantModel(7), "/api/plants/7/model"],
      [() => client.getPlantWaterRequest(7), "/api/plants/7/water-requests"],
      [() => client.getPlantAlerts(7), "/api/plants/7/alerts"],
      [() => client.getPlantDiagnoses(7), "/api/plants/7/diagnoses"],
      [() => client.getSpecies("basil"), "/api/species?q=basil"],
      [() => client.getDevices(), "/api/devices"],
    ];

    for (const [call, path] of cases) {
      const calls = stubFetch(sample);
      await expect(call()).resolves.toEqual(sample);
      expect(calls).toEqual([path]);
      vi.unstubAllGlobals();
    }
  });

  it("encodes the species query so spaces and specials cannot break the URL", async () => {
    const calls = stubFetch([]);
    await client.getSpecies("holy basil");
    expect(calls).toEqual(["/api/species?q=holy%20basil"]);
  });

  it("days is passed through as the query parameter", async () => {
    const calls = stubFetch({ plant_id: 7, readings: [], gaps: [] });
    await client.getPlantReadings(7, 90);
    expect(calls).toEqual(["/api/plants/7/readings?days=90"]);
  });
});

describe("client: errors always come back in the 10.6 shape", () => {
  it("throws the server's 10.6 body when it has one", async () => {
    stubFetch(errBody, false, 404);
    const err = (await client.getPlant(7).catch((e: unknown) => e)) as ApiError;
    expect(err).toEqual({ error: { code: "not_found", message: "Plant not found" } });
  });

  it("wraps a non-JSON error body (proxy page, empty body) into the 10.6 shape", async () => {
    stubFetch("<html>502 Bad Gateway</html>", false, 502);
    const err = (await client.getPlants().catch((e: unknown) => e)) as ApiError;
    expect(err.error.code).toBe("unknown");
    expect(err.error.message).toContain("502");
  });

  it("never throws a non-ApiError object", async () => {
    stubFetch(errBody, false, 409);
    await expect(client.getPlantAlerts(7)).rejects.toHaveProperty("error.code");
    vi.unstubAllGlobals();
    stubFetch("gateway timeout", false, 504);
    await expect(client.getPlants()).rejects.toHaveProperty("error.code");
  });
});

describe("client: mock mode still serves the mock files", () => {
  it("does not call fetch at all while mock mode is on", async () => {
    client.setMockMode(true);
    const calls = stubFetch({});
    const plantList = await client.getPlants();
    expect(calls).toEqual([]); // no network request happened
    expect(Array.isArray(plantList)).toBe(true);
    expect(plantList.length).toBeGreaterThan(0);
  });
});
