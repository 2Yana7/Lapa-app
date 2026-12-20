import { apiClient } from "@/lib/api-client";
import type { RecurrenceRule } from "./diary-recurrence";

export const healthKinds = [
  { value: "vaccination", label: "Прививка" },
  { value: "parasite_treatment", label: "Обработка от паразитов" },
  { value: "medication", label: "Приём лекарства" },
  { value: "vet_visit", label: "Визит к ветеринару" },
  { value: "feeding", label: "Кормление" },
  { value: "activity", label: "Активность" },
  { value: "other", label: "Наблюдение / другое" },
] as const;

type HealthKind = typeof healthKinds[number]["value"];
export { intervalText, parseRepeatInput, readInterval, timedRule, repeatUnits } from "./diary-recurrence";
export type { RepeatUnit, RecurrenceRule } from "./diary-recurrence";

export function reminderIsDue(timestamp: string, rule?: string, now = new Date()) {
  const date = new Date(timestamp);
  return date.getTime() <= now.getTime();
}

export function timeOf(timestamp: string | Date) {
  const date = new Date(timestamp);
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${hours}:${minutes}`;
}
export type DiaryMode = "plan" | "history";
type EntryFields = { pet: number; event_type: HealthKind; title: string; description: string; color?: string; series_id?: string | null };
type VaccinePlan = {
  is_rabies: boolean;
  valid_until: string | null;
  preparation_days: number | null;
};
export type CareEvent = EntryFields & {
  id: number;
  occurred_at: string;
  metadata: { is_rabies?: boolean; automatic?: boolean; recurrence_rule?: string };
};
export type Reminder = EntryFields & VaccinePlan & {
  feeding_plan?: number | null;
  id: number; due_at: string; preparation_for: number | null; recurrence_rule: RecurrenceRule;
};
export type DiaryEntry = EntryFields & VaccinePlan & {
  feeding_plan?: number | null;
  id: number; date: string; timestamp: string; mode: DiaryMode; automatic: boolean;
  preparation_for?: number | null;
  recurrence_rule?: RecurrenceRule;
  metadata?: CareEvent["metadata"];
};

export const healthApi = {
  history: () => apiClient.get<CareEvent[]>("/api/care-events/"),
  plans: () => apiClient.get<Reminder[]>("/api/reminders/?status=active"),
  save: (mode: DiaryMode, fields: EntryFields, timestamp: string, vaccine: VaccinePlan, rule: RecurrenceRule, entry?: DiaryEntry, targets?: number[]) => {
    const path = mode === "plan" ? "/api/reminders/" : "/api/care-events/";
    const body = mode === "plan"
      ? { ...fields, ...vaccine, due_at: timestamp, recurrence_rule: rule }
      : {
        ...fields,
        occurred_at: timestamp,
        metadata: { ...entry?.metadata, is_rabies: vaccine.is_rabies },
        ...(!entry && rule ? { recurrence_rule: rule, preparation_days: vaccine.preparation_days } : {}),
      };
    if (!entry && targets && targets.length > 1) return apiClient.post(`${path}batch/`, { ...body, pets: targets });
    return !entry
      ? apiClient.post(path, body)
      : apiClient.request("PATCH", `${path}${entry.id}/`, body);
  },
  complete: (id: number, occurred_at: string) =>
    apiClient.post<{ event: CareEvent | null }>(`/api/reminders/${id}/complete/`, { occurred_at }),
  remove: (entry: DiaryEntry, scope: "occurrence" | "future") => entry.mode === "plan"
    ? apiClient.post(`/api/reminders/${entry.id}/cancel/`, { scope })
    : apiClient.post(`/api/care-events/${entry.id}/remove/`, { scope }),
};

export function kindLabel(kind: HealthKind) {
  return healthKinds.find((option) => option.value === kind)?.label ?? "Другое";
}

export function countDueReminders(plans: Reminder[]) {
  const now = new Date();
  return plans.filter((plan) => reminderIsDue(plan.due_at, plan.recurrence_rule, now)).length;
}

export function dayKey(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function dateForDay(day: string) {
  return new Date(`${day}T12:00:00`);
}

export function repeatDay(day: string, months: number) {
  const date = dateForDay(day);
  const target = new Date(date.getFullYear(), date.getMonth() + months, 1);
  const lastDay = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
  target.setDate(Math.min(date.getDate(), lastDay));
  return dayKey(target);
}

export function daysBefore(day: string, count: number) {
  const date = dateForDay(day);
  date.setDate(date.getDate() - count);
  return dayKey(date);
}

export function diaryTimestamp(day: string, mode: DiaryMode, time?: string) {
  if (time) return new Date(`${day}T${time}:00`).toISOString();
  const now = new Date();
  return mode === "history" && day === dayKey(now) ? now.toISOString() : dateForDay(day).toISOString();
}
