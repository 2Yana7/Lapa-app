export function formatAge(birthDate: string) {
  const birth = new Date(`${birthDate}T00:00:00`);
  const today = new Date();
  let months = (today.getFullYear() - birth.getFullYear()) * 12;
  months += today.getMonth() - birth.getMonth();

  if (today.getDate() < birth.getDate()) {
    months -= 1;
  }

  if (months < 12) {
    return `${Math.max(months, 0)} мес.`;
  }

  const years = Math.floor(months / 12);
  return `${years} ${yearWord(years)}`;
}

function yearWord(years: number) {
  const lastTwoDigits = years % 100;
  const lastDigit = years % 10;

  if (lastTwoDigits >= 11 && lastTwoDigits <= 14) return "лет";
  if (lastDigit === 1) return "год";
  if (lastDigit >= 2 && lastDigit <= 4) return "года";
  return "лет";
}

export function formatNumber(value: number) {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(value);
}

export function speciesName(species: "cat" | "dog") {
  return species === "cat" ? "кошка" : "собака";
}

export const activityNames = { low: "Низкая", normal: "Средняя", high: "Высокая" } as const;
