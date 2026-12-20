from calendar import monthrange
from datetime import timedelta
import re

from django.utils import timezone

from apps.care.models import CareEvent

from .models import Reminder

DAY_INTERVALS = {"daily": 1, "weekly": 7, "fortnightly": 14}
MONTH_INTERVALS = {"monthly": 1, "yearly": 12}
LEGACY_RULES = {
    **{name: ("days", count) for name, count in DAY_INTERVALS.items()},
    **{name: ("months", count) for name, count in MONTH_INTERVALS.items()},
}


def recurrence_interval(rule):
    if rule in LEGACY_RULES:
        return LEGACY_RULES[rule]
    match = re.fullmatch(r"(minutes|hours|days|weeks|months|years):([1-9][0-9]{0,7})", rule)
    if match:
        unit, count = match[1], int(match[2])
        limits = {"minutes": 52560000, "hours": 876000, "days": 36500, "weeks": 5200, "months": 1200, "years": 100}
        if count <= limits[unit]:
            return unit, count
    return None


def next_due_at(due_at, rule, after, anchor_day):
    unit, count = recurrence_interval(rule)
    if unit in {"minutes", "hours"}:
        step = timedelta(**{unit: count})
        passed = max(after - due_at, timedelta())
        return due_at + (passed // step + 1) * step

    start = timezone.localtime(due_at)
    latest_day = max(start.date(), timezone.localtime(after).date())
    if unit in {"days", "weeks"}:
        step = count * (7 if unit == "weeks" else 1)
        elapsed = (latest_day - start.date()).days
        return start + timedelta(days=(elapsed // step + 1) * step)

    step = count * (12 if unit == "years" else 1)
    elapsed = (latest_day.year - start.year) * 12 + latest_day.month - start.month
    months = max(1, elapsed // step) * step
    while True:
        year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
        month += 1
        day = min(anchor_day, monthrange(year, month)[1])
        candidate = start.replace(year=year, month=month, day=day)
        if candidate.date() > latest_day:
            return candidate
        months += step


def sync_preparation(reminder):
    child = Reminder.objects.select_for_update().filter(preparation_for=reminder).first()
    if child and child.status != Reminder.Status.ACTIVE:
        return
    if reminder.status != Reminder.Status.ACTIVE or not reminder.preparation_days:
        if child:
            child.delete()
        return

    due_at = timezone.localtime(reminder.due_at) - timedelta(days=reminder.preparation_days)
    Reminder.objects.update_or_create(
        preparation_for=reminder,
        defaults={
            "pet_id": reminder.pet_id,
            "event_type": CareEvent.EventType.PARASITE_TREATMENT,
            "title": "Обработка от паразитов перед прививкой",
            "description": "",
            "due_at": due_at,
            "status": Reminder.Status.ACTIVE,
            "color": reminder.color,
        },
    )


def create_following(reminder, after):
    """продолжает серию по исходному расписанию, сохраняя опорный день календаря"""
    rule = reminder.recurrence_rule
    if not rule or not recurrence_interval(rule):
        return None
    anchor = reminder.recurrence_anchor_day or timezone.localtime(reminder.due_at).day
    following = Reminder.objects.create(
        pet_id=reminder.pet_id,
        event_type=reminder.event_type,
        title=reminder.title,
        description=reminder.description,
        due_at=next_due_at(reminder.due_at, rule, after, anchor),
        is_rabies=reminder.is_rabies,
        preparation_days=reminder.preparation_days,
        recurrence_rule=rule,
        recurrence_anchor_day=anchor,
        series_id=reminder.series_id,
        feeding_plan_id=reminder.feeding_plan_id,
        color=reminder.color,
    )
    sync_preparation(following)
    return following


def cancel_series(series_id, pet_id):
    active = Reminder.objects.filter(series_id=series_id, pet_id=pet_id, status=Reminder.Status.ACTIVE)
    ids = list(active.values_list("id", flat=True))
    Reminder.objects.filter(preparation_for_id__in=ids, status=Reminder.Status.ACTIVE).update(
        status=Reminder.Status.CANCELLED, updated_at=timezone.now(),
    )
    active.update(status=Reminder.Status.CANCELLED, updated_at=timezone.now())


def deletion_scope(data):
    from rest_framework import serializers

    scope = data.get("scope", "future")
    if scope not in {"occurrence", "future"}:
        raise serializers.ValidationError({"scope": "Выберите одно событие или будущие повторы."})
    return scope
