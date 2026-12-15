// MoistureChart.tsx (task card C3): draws the 14-day sawtooth on Plant
// detail. This file only DRAWS — every decision (where the line breaks, where
// ticks go, which marker style a watering gets, what the hidden table
// contains) comes from chartData.ts, which is tested without a browser.
//
// Colours: none are written here. Every colour is a CSS variable in
// MoistureChart.css (D3 not delivered yet — card rule 8 / stop-and-ask Q1),
// so Design can retheme without touching this component. No inline styles
// (house rule 10.9).
import { Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { errorMessage } from "../../../api/client";
import { useMe, usePlantEvents, usePlantReadings } from "../../../api/hooks";
import { NO_READINGS_TEXT } from "../PlantDetailScreen";
import {
  AXIS_MAX,
  AXIS_MIN,
  buildGapLabels,
  CHART_DAYS,
  chartRows,
  ESTIMATED_NOTE,
  formatChartTime,
  GAP_LABEL_TEXT,
  hiddenTable,
  ownerTicks,
  thresholdY,
  usablePoints,
  wateringMarkers,
} from "./chartData";
import "./MoistureChart.css";

// One row of the drawn line (the chartData.ts shape the XAxis reads).
interface ChartRow {
  tMs: number;
  t?: string;
  moisturePct: number | null;
  estimated?: boolean;
}

interface TooltipProps {
  active?: boolean;
  payload?: Array<{ payload?: ChartRow }>;
}

// Q4 placeholder: time + soil moisture index + "time estimated" (13.4).
function ChartTooltip({ active, payload, timezone }: TooltipProps & { timezone?: string }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;
  if (!row || row.moisturePct === null || row.t === undefined) return null;
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-time">{formatChartTime(row.t, timezone)}</p>
      <p className="chart-tooltip-moisture">Soil moisture index: {row.moisturePct}</p>
      {row.estimated && <p className="chart-tooltip-note">{ESTIMATED_NOTE}</p>}
    </div>
  );
}

// Gap ranges under the chart (Q3 placeholder text). HTML, so the label is
// styleable and screen-reader friendly; the shaded area inside the chart is
// the visual cue.
function GapList({ gaps, timeZone }: { gaps: Array<{ startMs: number; endMs: number }>; timeZone?: string }) {
  return (
    <ul className="chart-gap-list">
      {gaps.map((gap) => (
        <li key={`${gap.startMs}-${gap.endMs}`}>
          {GAP_LABEL_TEXT} ({formatChartTime(new Date(gap.startMs).toISOString(), timeZone)} –{" "}
          {formatChartTime(new Date(gap.endMs).toISOString(), timeZone)})
        </li>
      ))}
    </ul>
  );
}

export default function MoistureChart({ plantId, moistureThreshold }: { plantId: number; moistureThreshold: number }) {
  const readingsQuery = usePlantReadings(plantId, CHART_DAYS);
  const eventsQuery = usePlantEvents(plantId, CHART_DAYS);
  const meQuery = useMe();
  const timezone = meQuery.data?.timezone;

  // 13.3 States: the panel has its own loading, error+retry and empty states.
  // Either failed request shows one error line; Retry refetches both, so a
  // second click can't leave one query still red (review fix).
  const queryError = readingsQuery.error ?? eventsQuery.error;
  if (readingsQuery.isLoading) {
    return (
      <div className="moisture-chart">
        <p className="screen-state">Loading the chart…</p>
      </div>
    );
  }

  if (queryError) {
    return (
      <div className="moisture-chart">
        <p className="screen-state screen-state--error">{errorMessage(queryError)}</p>
        <button
          type="button"
          className="retry-button"
          onClick={() => {
            if (readingsQuery.error) readingsQuery.refetch();
            if (eventsQuery.error) eventsQuery.refetch();
          }}
        >
          Retry
        </button>
      </div>
    );
  }

  const readings = readingsQuery.data?.readings ?? [];
  const gaps = readingsQuery.data?.gaps ?? [];
  const tableRows = hiddenTable(readings);
  const rows = chartRows(readings, gaps);
  if (tableRows.length === 0 || rows.length === 0) {
    return (
      <div className="moisture-chart">
        <p className="screen-state">{NO_READINGS_TEXT}</p>
      </div>
    );
  }

  const ticks = ownerTicks(readings, timezone ?? "UTC");
  const tickMap = new Map(ticks.map((tick) => [tick.tMs, tick.label]));
  // Markers are clamped to the drawn window (the readings' span), so an
  // event older than the earliest reading never lands off the chart.
  const drawn = usablePoints(readings);
  const markers = wateringMarkers(
    eventsQuery.data?.events ?? [],
    drawn[0]?.tMs,
    drawn[drawn.length - 1]?.tMs,
  );
  const gapLabels = buildGapLabels(gaps);

  return (
    <figure className="moisture-chart">
      <figcaption className="chart-sr-caption">14-day soil moisture chart</figcaption>
      <div className="moisture-chart-plot">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <XAxis
              type="number"
              dataKey="tMs"
              domain={["dataMin", "dataMax"]}
              ticks={ticks.map((tick) => tick.tMs)}
              tickFormatter={(tMs: number) => tickMap.get(tMs) ?? ""}
              interval={0}
              className="chart-axis"
            />
            <YAxis domain={[AXIS_MIN, AXIS_MAX]} ticks={[0, 25, 50, 75, 100]} className="chart-axis" width={34} />
            <Tooltip content={<ChartTooltip timezone={timezone} />} />
            <ReferenceLine y={thresholdY(moistureThreshold)} className="chart-threshold" />
            {markers.map((marker, index) => (
              <ReferenceLine
                key={`${marker.tMs}-${index}`}
                x={marker.tMs}
                className={`chart-marker chart-marker--${marker.style}`}
              />
            ))}
            {gapLabels.map((gap) => (
              <ReferenceArea key={`${gap.startMs}-${gap.endMs}`} x1={gap.startMs} x2={gap.endMs} className="chart-gap-area" />
            ))}
            <Line type="linear" dataKey="moisturePct" className="chart-line" dot={false} connectNulls={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      {gapLabels.length > 0 && <GapList gaps={gapLabels} timeZone={timezone} />}
      {/* 13.3: hidden table of the last 24 readings for screen readers. */}
      <table className="chart-sr-table">
        <caption>Last 24 soil moisture readings, newest first</caption>
        <thead>
          <tr>
            <th scope="col">Time</th>
            <th scope="col">Soil moisture index</th>
            <th scope="col">Time estimated</th>
          </tr>
        </thead>
        <tbody>
          {tableRows.map((row) => (
            <tr key={row.t}>
              <td>{formatChartTime(row.t, timezone)}</td>
              <td>{row.moisturePct}</td>
              <td>{row.estimated ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
