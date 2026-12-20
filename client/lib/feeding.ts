import { apiClient } from "./api-client";
import type { EnergyEstimate } from "./types";

export type RationItem = {
  food_id: number | null;
  name: string;
  role: "base" | "treat";
  kcal_per_100g: string;
  share_percent: string;
  grams_per_day: string;
  feeding_purpose: "unknown" | "complete" | "complementary" | "treat";
  energy_is_estimated: boolean;
};
export type RationCalculation = {
  energy: EnergyEstimate;
  items: Array<RationItem & { daily_kcal: number; daily_grams: number; meal_grams: number | null }>;
  treat_kcal: number;
  base_kcal: number;
  meal_count: number;
  warnings: string[];
  formula: string;
};
export type FeedingPlan = {
  id: number;
  pet: number;
  items: RationItem[];
  feeding_times: string[];
  reminders_enabled: boolean;
  calculation: RationCalculation;
};
export type FeedingDraft = Pick<FeedingPlan, "pet" | "items" | "feeding_times" | "reminders_enabled">;

export function newRationItem(role: RationItem["role"]): RationItem {
  return { food_id: null, name: "", role, kcal_per_100g: "", share_percent: role === "base" ? "100" : "0",
    grams_per_day: "0", feeding_purpose: "unknown", energy_is_estimated: false };
}

export function equalBaseShares(items: RationItem[]) {
  const count = items.filter((item) => item.role === "base").length;
  let position = 0;
  const share = count ? Math.floor(10000 / count) / 100 : 0;
  return items.map((item) => item.role === "treat" ? item : {
    ...item, share_percent: String(++position === count ? Number((100 - share * (count - 1)).toFixed(2)) : share),
  });
}

export const feedingApi = {
  current: (pet: number) => apiClient.get<FeedingPlan[]>(`/api/feeding-plans/?pet=${pet}`),
  save: (draft: FeedingDraft) => apiClient.put<FeedingPlan>("/api/feeding-plans/current/", draft),
};
