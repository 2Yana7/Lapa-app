export const repeatUnits = [
  { value: "minutes", label: "Минуты", short: "мин" },
  { value: "hours", label: "Часы", short: "ч" },
  { value: "days", label: "Дни", short: "дн" },
  { value: "weeks", label: "Недели", short: "нед" },
  { value: "months", label: "Месяцы", short: "мес" },
  { value: "years", label: "Годы", short: "г" },
] as const;
export type RepeatUnit = typeof repeatUnits[number]["value"];
export type RecurrenceRule = string;
const previousRules: Record<string, string> = {
  daily: "days:1", weekly: "weeks:1", fortnightly: "weeks:2", monthly: "months:1", yearly: "years:1",
};

export function readInterval(rule: string) {
  const [unit, amount] = (previousRules[rule] ?? rule).split(":");
  const option = repeatUnits.find((item) => item.value === unit);
  return option && amount ? { unit: option.value, amount, short: option.short } : null;
}

export function timedRule(rule?: string) {
  const unit = readInterval(rule ?? "")?.unit;
  return unit === "hours" || unit === "minutes";
}

// месяцы и годы отсчитываются по календарю, более короткие интервалы задаются с точностью до минуты
export function parseRepeatInput(value: string): string | null {
  const units: Record<string, RepeatUnit> = {
    мин: "minutes", минута: "minutes", минуты: "minutes", минут: "minutes",
    ч: "hours", час: "hours", часа: "hours", часов: "hours",
    д: "days", дн: "days", день: "days", дня: "days", дней: "days",
    нед: "weeks", неделя: "weeks", недели: "weeks", недель: "weeks",
    мес: "months", месяц: "months", месяца: "months", месяцев: "months",
    г: "years", год: "years", года: "years", лет: "years",
  };
  const text = value.trim().toLowerCase();
  const parts = [...text.matchAll(/(\d+)\s*([а-яё]+)\.?/g)];
  if (!parts.length || text.replace(/\d+\s*[а-яё]+\.?/g, "").trim()) return null;
  const factors = { minutes: 1, hours: 60, days: 1440, weeks: 10080 };
  let minutes = 0;
  for (const part of parts) {
    const count = Number(part[1]);
    const unit = units[part[2]];
    if (!unit || !Number.isSafeInteger(count) || count < 1) return null;
    if (unit === "months" || unit === "years") {
      return parts.length === 1 && count <= (unit === "months" ? 1200 : 100) ? `${unit}:${count}` : null;
    }
    minutes += count * factors[unit];
  }
  return minutes > 0 && minutes <= 52560000 ? `minutes:${minutes}` : null;
}

export function intervalText(rule: string) {
  const interval = readInterval(rule);
  if (!interval) return "";
  if (interval.unit !== "minutes" && interval.unit !== "hours") return `${interval.amount} ${interval.short}`;
  let minutes = Number(interval.amount) * (interval.unit === "hours" ? 60 : 1);
  const days = Math.floor(minutes / 1440);
  minutes %= 1440;
  const hours = Math.floor(minutes / 60);
  minutes %= 60;
  return [days && `${days} дн`, hours && `${hours} ч`, minutes && `${minutes} мин`].filter(Boolean).join(" ");
}
