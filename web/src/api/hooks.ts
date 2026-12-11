// One TanStack Query hook per endpoint the screens use (C2 section 4.2; C3
// adds readings/events). Screens call hooks, never client functions or mocks
// directly. Each hook returns { data, isLoading, error, refetch } — refetch
// powers the retry button in every error state.
// Write actions come later.
import { useQuery } from "@tanstack/react-query";
import * as client from "./client";

// GET /api/plants — the account's plant list (Home screen).
export function usePlants() {
  return useQuery({ queryKey: ["plants"], queryFn: client.getPlants });
}

// GET /api/plants/:id — one plant in full (Plant detail screen).
// Pass enabled: false when the id from the URL is not usable, so no request
// fires (a bad URL like /plants/abc must not call /api/plants/NaN).
export function usePlant(plantId: number, options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: ["plant", plantId],
    queryFn: () => client.getPlant(plantId),
    enabled: options?.enabled ?? true,
  });
}

// GET /api/plants/:id/alerts — open alerts; the Plant detail screen checks
// this for the offline banner (device_offline open) per 13.3.
export function usePlantAlerts(plantId: number, options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: ["plant", plantId, "alerts"],
    queryFn: () => client.getPlantAlerts(plantId),
    enabled: options?.enabled ?? true,
  });
}

// --- C3 additions (the chart). The card lists hooks.ts additions as
// "readings and events only"; useMe is the one extra (disclosed in the PR)
// because the 13.3 tick rule needs the owner's time zone from GET /api/me.

// GET /api/plants/:id/readings?days=N — the moisture line + reported gaps.
// days is 1-90 (the server refuses values outside that); the chart uses
// C3's 14-day window.
export function usePlantReadings(plantId: number, days: number, options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: ["plant", plantId, "readings", days],
    queryFn: () => client.getPlantReadings(plantId, days),
    enabled: options?.enabled ?? true,
  });
}

// GET /api/plants/:id/events?days=N — the watering markers.
export function usePlantEvents(plantId: number, days: number, options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: ["plant", plantId, "events", days],
    queryFn: () => client.getPlantEvents(plantId, days),
    enabled: options?.enabled ?? true,
  });
}

// GET /api/me — the signed-in account; the chart reads `timezone` from it so
// the 2-day ticks land on local midnights in the owner's zone (13.3).
export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: client.getMe });
}
