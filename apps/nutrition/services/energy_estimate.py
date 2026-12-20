"""Калорийность корма по гарантированному анализу, если на упаковке её нет.

Модифицированные коэффициенты Этуотера (NRC, 2006) для готовых кормов кошек
и собак: белок и безазотистые экстрактивные вещества (БЭВ) — 3,5 ккал/г, жир —
8,5 ккал/г. БЭВ = 100 − белок − жир − клетчатка − зола − влага. Оценка
приблизительная (порядка ±10%), поэтому результат помечается как расчётный.
"""

REQUIRED = ("protein", "fat", "fiber", "ash", "moisture")


def estimate_energy_kcal_per_100g(nutrients: dict) -> float | None:
    values = {}
    for key in REQUIRED:
        nutrient = nutrients.get(key)
        if not nutrient or str(nutrient.get("unit", "")).strip() != "%":
            return None
        values[key] = float(nutrient["value"])

    nfe = 100 - sum(values.values())
    if nfe < 0:
        return None

    kcal = 3.5 * values["protein"] + 8.5 * values["fat"] + 3.5 * nfe
    return round(kcal, 1)
