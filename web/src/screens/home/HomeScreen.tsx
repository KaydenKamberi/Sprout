import "./HomeScreen.css";
import { Link } from "react-router";
import { errorMessage } from "../../api/client";
import { usePlants } from "../../api/hooks";
import type { PlantSummary } from "../../api/types";

// --- Plain decision functions (card C2: pulled out of the screen so tests
// --- need no browser) ---

// Status words fixed by Kayden (C2 Q3 answered): "OK", "Needs attention"
// (also covers a retired stake), "Stake offline" (the stake stopped syncing,
// matching the banner), "No readings yet" (matches the 13.3 empty state).
export function statusLabel(status: PlantSummary["status"]): string {
  switch (status) {
    case "ok":
      return "OK";
    case "attention":
      return "Needs attention";
    case "offline":
      return "Stake offline";
    case "no_data":
      return "No readings yet";
  }
}

// 13.4: moisture is always labelled "Soil moisture index", never "water
// content" or a bare exact percent.
export function moistureLine(moisturePct: number | null): string {
  return moisturePct === null
    ? "Soil moisture index: no readings yet"
    : `Soil moisture index: ${moisturePct}`;
}

// --- Screen ---
// C2 logic merged with D4's design system: shared classes from index.css
// (screen, screen-subtitle, block, ph-chip); C2-specific classes (plant-list,
// plant-status, ...) live in the C2 section of index.css. No per-screen CSS.
export default function HomeScreen() {
  const { data: plants, isLoading, error, refetch } = usePlants();

  if (isLoading) {
    return (
      <section className="screen">
        <h1>Home</h1>
        <p className="screen-state">Loading your plants…</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="screen">
        <h1>Home</h1>
        <p className="screen-state screen-state--error">{errorMessage(error)}</p>
        <button type="button" className="retry-button" onClick={() => refetch()}>
          Retry
        </button>
      </section>
    );
  }

  if (!plants || plants.length === 0) {
    return (
      <section className="screen">
        <h1>Home</h1>
        <p className="screen-state">No plants yet.</p>
      </section>
    );
  }

  return (
    <section className="screen">
      <h1>Home</h1>
      <p className="screen-subtitle">
        Your plants at a glance: status and the latest soil moisture index.
      </p>
      <ul className="plant-list">
        {plants.map((p) => (
          <li key={p.id} className="plant-card">
            <Link to={`/plants/${p.id}`} className="plant-link">
              <span className="plant-name">{p.name}</span>
              <span className={`plant-status plant-status--${p.status}`}>{statusLabel(p.status)}</span>
              <span className="plant-moisture">{moistureLine(p.moisture_pct)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
