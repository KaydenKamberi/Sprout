// chartData.test.ts (task card C3 section 6): the chart's decisions, tested
// without a browser. One describe block per card requirement.
import { describe, expect, it } from "vitest";
import {
  AXIS_MAX,
  AXIS_MIN,
  buildGapLabels,
  buildSegments,
  chartRows,
  formatChartTime,
  hiddenTable,
  ownerTicks,
  thresholdY,
  usablePoints,
  wateringMarkers,
} from "./chartData";
import type { PlantReading, ReadingGap, WateringEvent } from "../../../api/types";

const HOUR = 60 * 60 * 1000;
const MINUTE = 60 * 1000;
const t = (ms: number) => new Date(ms).toISOString();

function reading(ms: number, overrides: Partial<PlantReading> = {}): PlantReading {
  return { t: t(ms), moisture_pct: 42.5, lux: 8200, battery_mv: 3810, time_status: "synced", ...overrides };
}

function event(ms: number, delivery: WateringEvent["delivery"]): WateringEvent {
  return { t: t(ms), trigger: "auto", duration_ms: 8400, volume_ml: 60.0, delivery, moisture_before: 28.1 };
}

// 1. Breaks
describe("buildSegments: where the line breaks", () => {
  it("joins readings 1 hour apart into one segment", () => {
    const segments = buildSegments([reading(0), reading(HOUR)], []);
    expect(segments.length).toBe(1);
    expect(segments[0].points.length).toBe(2);
  });

  it("starts a new segment across a 4-hour space", () => {
    const segments = buildSegments([reading(0), reading(4 * HOUR)], []);
    expect(segments.length).toBe(2);
  });

  it("starts a new segment across a reported gap and labels it", () => {
    const gaps: ReadingGap[] = [{ start: t(10 * MINUTE), end: t(50 * MINUTE), reason: "dropped" }];
    const segments = buildSegments([reading(0), reading(HOUR)], gaps);
    expect(segments.length).toBe(2);
    expect(buildGapLabels(gaps).length).toBe(1);
  });
});

// 2. Exactly 3 hours ("more than 3 hours apart" breaks; exactly 3 does not)
describe("buildSegments: the 3-hour rule", () => {
  it("keeps readings exactly 3 hours apart joined", () => {
    const segments = buildSegments([reading(0), reading(3 * HOUR)], []);
    expect(segments.length).toBe(1);
  });
});

// 3. Unknown and estimated times
describe("unknown and estimated times", () => {
  it("never draws readings with unknown time", () => {
    const points = usablePoints([reading(0), reading(HOUR, { time_status: "unknown" }), reading(2 * HOUR)]);
    expect(points.length).toBe(2);
    expect(points.map((p) => p.tMs)).toEqual([0, 2 * HOUR]);
  });

  it("keeps estimated readings and marks them", () => {
    const points = usablePoints([reading(0, { time_status: "estimated" })]);
    expect(points.length).toBe(1);
    expect(points[0].estimated).toBe(true);
  });

  it("never draws the unknown reading itself, and breaks only past 3 hours", () => {
    // 0h, 4h with an unknown reading at 2h: two drawn points, one break,
    // and the 2h reading appears in no row.
    const rows = chartRows(
      [reading(0), reading(2 * HOUR, { time_status: "unknown" }), reading(4 * HOUR)],
      [],
    );
    expect(rows.some((row) => row.t === t(2 * HOUR))).toBe(false);
    expect(rows.filter((row) => row.moisturePct === null).length).toBe(1);
  });
});

// 4. Markers: ok drawn differently from failed or refused
describe("wateringMarkers", () => {
  it("gives ok a different style from failed and refused", () => {
    const markers = wateringMarkers([event(0, "ok"), event(HOUR, "failed"), event(2 * HOUR, "refused")]);
    expect(markers.map((m) => m.style)).toEqual(["ok", "problem", "problem"]);
    expect(markers[0].style).not.toBe(markers[1].style);
  });

  it("gives unchecked its own placeholder style (C3 Q2)", () => {
    const markers = wateringMarkers([event(0, "unchecked")]);
    expect(markers[0].style).toBe("unchecked");
  });

  it("drops events outside the drawn window, keeps the rest", () => {
    const markers = wateringMarkers(
      [event(0, "ok"), event(HOUR, "failed"), event(5 * HOUR, "ok")],
      HOUR,
      4 * HOUR,
    );
    expect(markers.map((m) => m.tMs)).toEqual([HOUR]);
    // Without a window nothing is dropped.
    expect(wateringMarkers([event(0, "ok")]).length).toBe(1);
  });
});

// 5. Ticks: every 2 days in the owner's zone, across the November DST change
// (America/Los_Angeles, DST ends Sun 1 Nov 2026).
describe("ownerTicks", () => {
  const start = Date.parse("2026-10-30T12:00:00Z");
  const fortnight = Array.from({ length: 24 * 14 + 1 }, (_, i) => reading(start + i * HOUR));

  it("puts a tick every 2 local days across 14 days", () => {
    const ticks = ownerTicks(fortnight, "America/Los_Angeles");
    expect(ticks.length).toBe(8); // Oct 30, Nov 1, 3, 5, 7, 9, 11, 13
    for (const tick of ticks) {
      const hour = new Intl.DateTimeFormat("en-US", { timeZone: "America/Los_Angeles", hourCycle: "h23", hour: "2-digit" }).format(
        new Date(tick.tMs),
      );
      expect(hour).toBe("00"); // every tick is a local midnight
    }
  });

  it("lands midnights correctly across the daylight-saving change", () => {
    const ticks = ownerTicks(fortnight, "America/Los_Angeles");
    const deltas = ticks.slice(1).map((tick, i) => tick.tMs - ticks[i].tMs);
    // Nov 1 -> Nov 3 spans the "fall back" (it happens 2 a.m. Sun 1 Nov, so
    // Nov 1's midnight is still PDT): 2 local days = 49 hours there.
    expect(deltas[0]).toBe(48 * HOUR);
    expect(deltas[1]).toBe(49 * HOUR);
    // Every other pair of local days is a plain 48 hours.
    expect(deltas.slice(2).every((d) => d === 48 * HOUR)).toBe(true);
  });

  it("returns no ticks without readable readings", () => {
    expect(ownerTicks([reading(0, { time_status: "unknown" })], "America/Los_Angeles")).toEqual([]);
  });
});

// 6. Axis: fixed at 0-100; the threshold line is the plant's moisture_threshold.
describe("axis", () => {
  it("is fixed at 0-100", () => {
    expect(AXIS_MIN).toBe(0);
    expect(AXIS_MAX).toBe(100);
  });

  it("draws the threshold line at the plant's moisture_threshold", () => {
    expect(thresholdY(30.0)).toBe(30.0);
    expect(thresholdY(45)).toBe(45);
  });

  it("keeps a threshold set to the axis bounds inside the drawn range", () => {
    expect(thresholdY(AXIS_MIN)).toBe(AXIS_MIN);
    expect(thresholdY(AXIS_MAX)).toBe(AXIS_MAX);
  });
});

// 7. Hidden table: exactly the last 24 readings, newest first (the
// documented order, matching the table's caption).
describe("hiddenTable", () => {
  it("holds exactly the last 24 readings, newest first", () => {
    const rows = hiddenTable(Array.from({ length: 30 }, (_, i) => reading(i * HOUR)));
    expect(rows.length).toBe(24);
    expect(rows[0].t).toBe(t(29 * HOUR));
    expect(rows[23].t).toBe(t(6 * HOUR));
  });
});

// Supporting decisions the component relies on.
describe("chartRows and formatChartTime", () => {
  it("inserts one null row between segments", () => {
    const rows = chartRows([reading(0), reading(4 * HOUR)], []);
    const breaks = rows.filter((row) => row.moisturePct === null);
    expect(breaks.length).toBe(1);
  });

  it("falls back to UTC when the owner's zone has not loaded", () => {
    expect(formatChartTime("2026-12-08T14:00:00Z")).toBe("2026-12-08 14:00:00 UTC");
  });

  it("formats in the owner's zone", () => {
    expect(formatChartTime("2026-12-08T14:00:00Z", "America/Los_Angeles")).toBe("Dec 8, 6:00 AM");
  });
});
