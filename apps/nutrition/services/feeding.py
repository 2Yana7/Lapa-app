from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from apps.pets.services.energy import estimate_daily_energy
from apps.reminders.models import Reminder


def rounded(value):
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def calculate_ration(pet, items, feeding_times):
    estimate = estimate_daily_energy(pet)
    target = Decimal(estimate.daily_kcal)
    extras = sum((Decimal(item["grams_per_day"]) * Decimal(item["kcal_per_100g"]) / 100
                  for item in items if item["role"] == "treat"), Decimal(0))
    available = max(Decimal(0), target - extras)
    meals = len(feeding_times) or 1
    result, warnings = [], []
    if extras >= target:
        warnings.append("Лакомства занимают всю суточную калорийность. Уменьшите их количество и пересохраните рацион.")
    for item in items:
        kcal100 = Decimal(item["kcal_per_100g"])
        kcal = available * Decimal(item["share_percent"]) / 100 if item["role"] == "base" else Decimal(item["grams_per_day"]) * kcal100 / 100
        grams = kcal * 100 / kcal100
        result.append({**item, "daily_kcal": rounded(kcal), "daily_grams": rounded(grams),
                       "meal_grams": rounded(grams / meals) if item["role"] == "base" else None})
        if item.get("energy_is_estimated"):
            warnings.append(f"{item['name']}: калорийность рассчитана приблизительно; уточните её по упаковке.")
        if item["role"] == "base" and item.get("feeding_purpose") != "complete":
            warnings.append(f"{item['name']}: полнорационность не подтверждена. Проверьте маркировку продукта.")
    return {"energy": estimate.as_dict(), "items": result, "treat_kcal": rounded(extras),
            "base_kcal": rounded(available), "meal_count": meals, "warnings": warnings,
            "formula": "Граммы = выделенные на продукт ккал × 100 / ккал на 100 г. Лакомства вычитаются из суточного бюджета."}


def sync_feeding_reminders(plan):
    active = list(plan.reminders.select_for_update().filter(status=Reminder.Status.ACTIVE).order_by("due_at"))
    wanted = set(plan.feeding_times) if plan.reminders_enabled else set()
    kept = set()
    now = timezone.localtime()
    for reminder in active:
        clock = timezone.localtime(reminder.due_at).strftime("%H:%M")
        if clock in wanted and clock not in kept:
            kept.add(clock)
        else:
            reminder.status = Reminder.Status.CANCELLED
            reminder.save(update_fields=["status", "updated_at"])
    for clock in sorted(wanted - kept):
        due = timezone.make_aware(datetime.combine(now.date(), time.fromisoformat(clock)))
        if due <= now:
            due += timedelta(days=1)
        Reminder.objects.create(
            pet=plan.pet, feeding_plan=plan, event_type="feeding", title="Кормление",
            description="Текущий рацион и порции указаны в разделе «Питание».",
            due_at=due, recurrence_rule="days:1", recurrence_anchor_day=due.day,
        )
