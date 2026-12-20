import type { AnalysisMetric, FoodDraft } from "@/lib/types";

export const emptyFood: FoodDraft = {
  name: "",
  brand: "",
  source_url: "",
  source_title: "",
  target_species: "cat",
  composition_text: "",
  life_stage: "all",
  is_for_neutered: false,
  target_size: "any",
  dietary_profile: "standard",
  feeding_purpose: "unknown",
  food_form: "unknown",
  energy_kcal_per_100g: null,
};

export const lifeStageOptions = [
  { value: "all", label: "Для всех возрастов" },
  { value: "junior", label: "Для растущих" },
  { value: "adult", label: "Для взрослых" },
  { value: "senior", label: "Для пожилых" },
] as const;

export const targetSizeOptions = [
  { value: "any", label: "Любой размер" },
  { value: "small", label: "Мелкие" },
  { value: "medium", label: "Средние" },
  { value: "large", label: "Крупные" },
] as const;

export const dietaryProfileOptions = [
  { value: "standard", label: "Стандартный" },
  { value: "weight_control", label: "Контроль веса" },
  { value: "hypoallergenic", label: "Гипоаллергенный" },
  { value: "sensitive_digestion", label: "Чувствительное пищеварение" },
  { value: "urinary", label: "Мочевыделительная система" },
  { value: "renal", label: "Почечный" },
  { value: "joint_support", label: "Суставы" },
  { value: "skin_coat", label: "Кожа и шерсть" },
  { value: "hairball", label: "Комки шерсти" },
  { value: "dental", label: "Полость рта" },
  { value: "cardiac", label: "Сердце" },
  { value: "diabetic", label: "Контроль глюкозы" },
  { value: "hepatic", label: "Печень" },
] as const;

export const feedingPurposeOptions = [
  { value: "unknown", label: "Не указано" },
  { value: "complete", label: "Полнорационный" },
  { value: "complementary", label: "Дополнительный" },
  { value: "treat", label: "Лакомство" },
] as const;

export const foodFormOptions = [
  { value: "unknown", label: "Не указано" },
  { value: "dry", label: "Сухой" },
  { value: "wet", label: "Влажный" },
] as const;

export const metricStatusNames: Record<AnalysisMetric["status"], string> = {
  good: "хорошо",
  mixed: "с оговорками",
  poor: "требует внимания",
  unknown: "мало данных",
  not_applicable: "не требуется",
};

export const impactNames: Record<string, string> = {
  positive: "соответствует",
  neutral: "учтено",
  warning: "особенность",
  critical: "ограничение",
};

export function levelFromDelta(delta: number) {
  if (delta > 0) return "positive";
  if (delta < 0) return "critical";
  return "neutral";
}

// главные ответы идут первыми: роль в рационе, общая персональная
// совместимость и отдельная поддержка особенностей здоровья
export function personalMetrics(metrics: AnalysisMetric[]) {
  const applicableMetrics = metrics.filter(
    (metric) => metric.code !== "special_support" || metric.status !== "not_applicable",
  );
  const priority = (metric: AnalysisMetric) =>
    metric.code === "main_ration"
      ? 0
      : metric.code === "personal"
        ? 1
        : metric.code === "special_support"
          ? 2
          : 3;
  return applicableMetrics
    .map((metric, index) => ({ metric, index }))
    .sort((left, right) => priority(left.metric) - priority(right.metric) || left.index - right.index)
    .map(({ metric }) => metric);
}
