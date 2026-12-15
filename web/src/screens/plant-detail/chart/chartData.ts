// chartData.ts (task card C3): every DECISION the moisture chart makes, in
// plain functions that vitest can test without a browser (card section 4,
// "Keep the logic out of the drawing"). MoistureChart.tsx only draws what
// these functions return.
//
// The rules come from spec 13.3 (chart) and 13.2 (shapes): moisture_pct as a
// line on a fixed 0-100 axis over 14 days in the owner's time zone, a tick
// every 2 days, a dashed threshold line, a marker at each watering (ok drawn
// differently from failed/refused), the line breaks wherever readings are
// more than 3 hours apart or a gap is reported, estimated times are drawn
// like the rest (the tooltip notes "time estimated"), unknown times are
// never drawn, and a hidden table serves the last 24 readings.
import type { PlantReading, ReadingGap, WateringEvent } from "../../../api/types";

// From spec 16.2 (server constants): chart shows 14 days and the line breaks
// at gaps over 3 h ("more than 3 hours apart", so exactly 3 h stays joined).
export const CHART_DAYS = 14;
export const AXIS_MIN = 0;
export const AXIS_MAX = 100;

// 13.3: the dashed horizontal line is drawn at the plant's own
// moisture_threshold. A function so the value the chart draws is tested
// (card test 6) instead of inlined in the component.
export function thresholdY(moistureThreshold: number): number {
  return moistureThreshold;
}

const BREAK_MS = 3 * 60 * 60 * 1000;
const HOUR_MS = 60 * 60 * 1000;
const DAY_MS = 24 * HOUR_MS;

// C3 stop-and-ask Q3 placeholder: wording for a reported gap, to be
// confirmed by the team (flagged in the PR with the other placeholders).
export const GAP_LABEL_TEXT = "Sensor data missing";

// 13.4: the note attached to estimated times.
export const ESTIMATED_NOTE = "time estimated";

// 13.3: the hidden table holds exactly the last 24 readings.
const TABLE_ROWS = 24;

// --- Shapes the drawing side consumes ---

// One usable reading: a known time and a moisture value to draw.
export interface ChartPoint {
  tMs: number;
  t: string;
  moisturePct: number;
  estimated: boolean;
}

// A run of points joined by one unbroken line.
export interface ChartSegment {
  points: ChartPoint[];
}

// One row of the drawn line. A null moisturePct is the break between two
// segments (Recharts skips nulls, so the line visibly splits there).
export interface ChartRow {
  tMs: number;
  t?: string;
  moisturePct: number | null;
  estimated?: boolean;
}

export interface GapRange {
  startMs: number;
  endMs: number;
}

// style: ok = pump ran and the moisture check passed; problem = failed or
// refused (C3 Q1 placeholder look); unchecked = delivery check never ran
// (C3 Q2 placeholder: its own dotted style until the team answers).
export interface WateringMarker {
  tMs: number;
  style: "ok" | "problem" | "unchecked";
}

export interface ChartTick {
  tMs: number;
  label: string;
}

export interface HiddenTableRow {
  t: string;
  moisturePct: number;
  estimated: boolean;
}

// --- Time-zone helpers (13.3: days and ticks land on local midnights in the
// --- owner's zone; no date library is available, so the offset comes from
// --- Intl and the DST-safe conversion runs twice) ---

// The zone's offset from UTC in milliseconds at a given instant.
function zoneOffsetMs(utcMs: number, timeZone: string): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(utcMs));
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  const asUtc = Date.UTC(get("year"), get("month") - 1, get("day"), get("hour"), get("minute"), get("second"));
  return Math.round((asUtc - utcMs) / 60000) * 60000;
}

// The calendar date ("YYYY-MM-DD") an instant falls on in the zone. en-CA
// formats exactly this way.
function localDateString(tMs: number, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(tMs));
}

// The UTC instant of local midnight (00:00) of a date in the zone. Two
// iterations settle the offset across a daylight-saving change.
function localMidnightMs(dateStr: string, timeZone: string): number {
  const guess = Date.parse(`${dateStr}T00:00:00Z`);
  let t = guess - zoneOffsetMs(guess, timeZone);
  t = guess - zoneOffsetMs(t, timeZone);
  return t;
}

// A later calendar date, counted in plain days over UTC.
function addDays(dateStr: string, days: number): string {
  return new Date(Date.parse(`${dateStr}T00:00:00Z`) + days * DAY_MS).toISOString().slice(0, 10);
}

// --- The decisions ---

// Readings the chart may draw: a parseable time (unknown times are never
// drawn, 13.3) and a moisture value. Kept in time order.
export function usablePoints(readings: PlantReading[]): ChartPoint[] {
  return readings
    .filter((r) => r.time_status !== "unknown" && r.moisture_pct !== null && !Number.isNaN(Date.parse(r.t)))
    .map((r) => ({
      tMs: Date.parse(r.t),
      t: r.t,
      moisturePct: r.moisture_pct as number,
      estimated: r.time_status === "estimated",
    }))
    .sort((a, b) => a.tMs - b.tMs);
}

// Reported gaps as milliseconds, earliest first, ready for both the segment
// logic and the shaded areas under the chart.
export function buildGapLabels(gaps: ReadingGap[]): GapRange[] {
  return gaps
    .map((g) => ({ startMs: Date.parse(g.start), endMs: Date.parse(g.end) }))
    .filter((g) => !Number.isNaN(g.startMs) && !Number.isNaN(g.endMs))
    .sort((a, b) => a.startMs - b.startMs);
}

// Turns readings into line segments. The line breaks between two readings
// more than BREAK_MS apart, or with a reported gap covering the space
// between them (13.3). Estimated readings stay in; unknown ones never got in.
export function buildSegments(readings: PlantReading[], gaps: ReadingGap[]): ChartSegment[] {
  const points = usablePoints(readings);
  if (points.length === 0) return [];
  const ranges = buildGapLabels(gaps);
  const segments: ChartSegment[] = [{ points: [points[0]] }];
  for (let i = 1; i < points.length; i++) {
    const current = segments[segments.length - 1];
    const previous = current.points[current.points.length - 1];
    const next = points[i];
    const gapBetween = ranges.some((g) => g.startMs < next.tMs && g.endMs > previous.tMs);
    if (next.tMs - previous.tMs > BREAK_MS || gapBetween) {
      segments.push({ points: [next] });
    } else {
      current.points.push(next);
    }
  }
  return segments;
}

// Flattens the tested segments into one array for Recharts, inserting a null
// row in each space between segments. Pure shape conversion — no decisions.
export function chartRows(readings: PlantReading[], gaps: ReadingGap[]): ChartRow[] {
  const segments = buildSegments(readings, gaps);
  const rows: ChartRow[] = [];
  segments.forEach((segment, index) => {
    if (index > 0) {
      const previous = segments[index - 1].points[segments[index - 1].points.length - 1];
      const next = segment.points[0];
      rows.push({ tMs: (previous.tMs + next.tMs) / 2, moisturePct: null });
    }
    for (const point of segment.points) {
      rows.push({ tMs: point.tMs, t: point.t, moisturePct: point.moisturePct, estimated: point.estimated });
    }
  });
  return rows;
}

// One marker per watering, ordered in time (13.3: ok drawn differently from
// failed/refused; unchecked gets its own placeholder style, C3 Q2). When a
// window is given, events outside it are dropped so no marker is drawn off
// the chart.
export function wateringMarkers(
  events: WateringEvent[],
  windowStartMs?: number,
  windowEndMs?: number,
): WateringMarker[] {
  const markers = events
    .filter((e) => !Number.isNaN(Date.parse(e.t)))
    .map((e) => ({
      tMs: Date.parse(e.t),
      style: e.delivery === "ok" ? ("ok" as const) : e.delivery === "unchecked" ? ("unchecked" as const) : ("problem" as const),
    }))
    .sort((a, b) => a.tMs - b.tMs);
  if (windowStartMs === undefined || windowEndMs === undefined) return markers;
  return markers.filter((m) => m.tMs >= windowStartMs && m.tMs <= windowEndMs);
}

// A tick every 2 days across the chart, at local midnights in the owner's
// time zone (13.3). Ticks start at the local date of the first reading and
// stop at the latest reading; the chart clips anything outside its data.
export function ownerTicks(readings: PlantReading[], timeZone: string): ChartTick[] {
  const points = usablePoints(readings);
  if (points.length === 0) return [];
  const startDay = localDateString(points[0].tMs, timeZone);
  const endMs = points[points.length - 1].tMs;
  const labelFormat = new Intl.DateTimeFormat("en-US", { timeZone, month: "short", day: "numeric" });
  const ticks: ChartTick[] = [];
  for (let day = 0; ; day += 2) {
    const tMs = localMidnightMs(addDays(startDay, day), timeZone);
    if (tMs > endMs) break;
    ticks.push({ tMs, label: labelFormat.format(new Date(tMs)) });
  }
  return ticks;
}

// Exactly the last 24 readable readings, newest first (13.3). The order is
// documented here: newest first, matching the table's caption.
export function hiddenTable(readings: PlantReading[]): HiddenTableRow[] {
  return usablePoints(readings)
    .slice(-TABLE_ROWS)
    .reverse()
    .map((p) => ({ t: p.t, moisturePct: p.moisturePct, estimated: p.estimated }));
}

// Tooltip and table time: the owner's zone when we have it, UTC fallback
// while /api/me loads (C3 Q4 placeholder).
export function formatChartTime(t: string, timeZone?: string): string {
  if (!timeZone) return `${t.replace("T", " ").replace("Z", "")} UTC`;
  return new Intl.DateTimeFormat("en-US", {
    timeZone,
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(Date.parse(t)));
}
