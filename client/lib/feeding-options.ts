type SelectableFood = { is_favorite: boolean; target_species: string; feeding_purpose: string };

export function foodsForRation<T extends SelectableFood>(foods: T[], role: "base" | "treat", species: string) {
  return foods.filter((food) => food.is_favorite && food.target_species === species
    && (role === "base" ? food.feeding_purpose === "complete" : food.feeding_purpose !== "complete"));
}

export function sortFeedingTimes(times: string[]) {
  return [...times].sort((a, b) => a.localeCompare(b));
}

export function nextFeedingTime(times: string[]) {
  const candidates = ["12:00", "08:00", "16:00", "20:00", ...Array.from({ length: 24 }, (_, hour) => `${String(hour).padStart(2, "0")}:00`)];
  return candidates.find((time) => !times.includes(time)) ?? "00:00";
}

// начальное расписание не зависит от количества кормлений, выбранного владельцем
export function recommendedMealCount(birthDate: string, now = new Date()) {
  const birth = new Date(`${birthDate}T12:00:00`);
  if (!Number.isFinite(birth.getTime())) return 2;
  const months = (now.getFullYear() - birth.getFullYear()) * 12 + now.getMonth() - birth.getMonth()
    - (now.getDate() < birth.getDate() ? 1 : 0);
  return months < 6 ? 4 : months < 12 ? 3 : 2;
}
export function initialFeedingTimes(count: number) {
  return count === 4 ? ["08:00", "12:00", "16:00", "20:00"]
    : count === 3 ? ["08:00", "14:00", "20:00"] : ["08:00", "20:00"];
}
