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
export function usePlant(plantId: number) {
  return useQuery({
    queryKey: ["plant", plantId],
    queryFn: () => client.getPlant(plantId),
  });
}

// GET /api/plants/:id/alerts — open alerts; the Plant detail screen checks
// this for the offline banner (device_offline open) per 13.3.
export function usePlantAlerts(plantId: number) {
  return useQuery({
    queryKey: ["plant", plantId, "alerts"],
    queryFn: () => client.getPlantAlerts(plantId),
  });
}
