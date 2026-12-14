// One TanStack Query hook per endpoint C2 uses (task card C2, section 4.2).
// Screens call hooks, never client functions or mocks directly. Each hook
// returns { data, isLoading, error, refetch } — refetch powers the retry
// button in every error state.
// Readings/events hooks arrive with C3 (the chart); write actions come later.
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
