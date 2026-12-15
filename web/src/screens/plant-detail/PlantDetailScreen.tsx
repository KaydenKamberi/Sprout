import "./PlantDetailScreen.css";
import { useParams } from "react-router";
import { errorMessage } from "../../api/client";
import { usePlant, usePlantAlerts } from "../../api/hooks";
import MoistureChart from "./chart/MoistureChart";
import type { Alert, LatestReading, PlantDetail } from "../../api/types";

// --- Plain decision functions (card C2: pulled out of the screen so tests
// --- need no browser) ---

// Exact empty-state wordings from spec 13.3 (states).
export const NO_READINGS_TEXT =
  "No readings yet. The stake reports at its next sync, usually 11:30–12:40 on a school day.";
export const NO_STAKE_TEXT = "Assign a device.";
export const NOT_CALIBRATED_TEXT = "Enter calibration numbers so the stake can water.";
// Not spec-specified: the line shown when the alerts request itself fails
// (flagged in the PR with the other placeholder wordings).
export const ALERTS_ERROR_TEXT = "Couldn't load alerts.";

// Route ids come from the URL, so they can be anything (e.g. /plants/abc).
// Returns null for a non-numeric id so the screen shows "Plant not found."
// and no request fires at all (never /api/plants/NaN).
export function parsePlantId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  return Number(raw);
}

// Which empty states apply to this plant right now.
export function emptyStateLines(plant: PlantDetail): string[] {
  const lines: string[] = [];
  if (!plant.latest) lines.push(NO_READINGS_TEXT);
  if (!plant.device) lines.push(NO_STAKE_TEXT);
  if (!plant.calibrated) lines.push(NOT_CALIBRATED_TEXT);
  return lines;
}

// 13.4: the current moisture, always labelled "Soil moisture index".
// Null when there is no reading — the empty states carry the message then.
export function moistureLine(plant: PlantDetail): string | null {
  if (!plant.latest || plant.latest.moisture_pct === null) return null;
  return `Soil moisture index: ${plant.latest.moisture_pct}`;
}

// UTC placeholder: timestamps display as UTC ("… UTC") until timestamp
// rendering gets the owner's timezone (flagged in the PR; the chart work in
// C3 converts to the owner's zone per 13.3).
export function formatUtc(t: string): string {
  return `${t.replace("T", " ").replace("Z", "")} UTC`;
}

// The time of the latest reading, marked as estimated when it is one (13.4).
// C2 Q4 answered: B6 (answer 6) never picks a reading with no time as
// `latest`, so "Reading time unknown." is gone — a plant whose only readings
// have no time gets latest: null and the "No readings yet" empty state. If an
// unknown-time latest ever arrived anyway, we show no time line rather than a
// fake timestamp.
export function readingTimeLine(latest: LatestReading | null): string | null {
  if (!latest || latest.time_status === "unknown") return null;
  const estimated = latest.time_status === "estimated" ? " (time estimated)" : "";
  return `Read at ${formatUtc(latest.t)}${estimated}`;
}

// 13.3: when device_offline is open, a banner at the top says when the stake
// was last seen. Returns null (no banner) otherwise.
export function offlineBannerLine(alerts: Alert[], device: PlantDetail["device"]): string | null {
  if (!alerts.some((a) => a.type === "device_offline")) return null;
  const lastSeen = device?.last_seen ? ` Last seen ${formatUtc(device.last_seen)}.` : "";
  return `This stake is offline.${lastSeen}`;
}

// --- Screen ---
// C2 logic merged with D4's design system: shared classes from index.css
// (screen, block, ph-chip); C2-specific classes (offline-banner,
// moisture-line, ...) live in the C2 section of index.css. No per-screen CSS.
export default function PlantDetailScreen() {
  const { plantId } = useParams();
  const id = parsePlantId(plantId);
  const usable = id !== null;
  const { data: plant, isLoading, error, refetch } = usePlant(id ?? 0, { enabled: usable });
  const {
    data: alerts,
    error: alertsError,
    refetch: refetchAlerts,
  } = usePlantAlerts(id ?? 0, { enabled: usable });

  if (isLoading) {
    return (
      <section className="screen">
        <p className="screen-state">Loading plant…</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="screen">
        <p className="screen-state screen-state--error">{errorMessage(error)}</p>
        <button type="button" className="retry-button" onClick={() => refetch()}>
          Retry
        </button>
      </section>
    );
  }

  if (!plant) {
    return (
      <section className="screen">
        <p className="screen-state">Plant not found.</p>
      </section>
    );
  }

  const banner = alertsError ? null : offlineBannerLine(alerts ?? [], plant.device);
  const moisture = moistureLine(plant);
  const readingTime = readingTimeLine(plant.latest);
  const emptyLines = emptyStateLines(plant);

  return (
    <section className="screen">
      {banner && <p className="offline-banner">{banner}</p>}
      {alertsError && (
        <p className="screen-state screen-state--error">
          {ALERTS_ERROR_TEXT}{" "}
          <button type="button" className="retry-button" onClick={() => refetchAlerts()}>
            Retry
          </button>
        </p>
      )}
      <h1>{plant.name}</h1>
      {moisture && <p className="moisture-line">{moisture}</p>}
      {readingTime && <p className="reading-time">{readingTime}</p>}
      {emptyLines.length > 0 && (
        <ul className="empty-states">
          {emptyLines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      {/* C3: the 14-day moisture chart (this screen change is the only one
      the card allows here). */}
      <MoistureChart plantId={plant.id} moistureThreshold={plant.moisture_threshold} />
      <div className="block">
        <span className="ph-chip">Stat cards, water now and the learning model arrive with later cards</span>
      </div>
    </section>
  );
}
