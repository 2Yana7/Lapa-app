from django.db import models
from django.core.validators import RegexValidator
import uuid

from apps.care.models import CareEvent
from apps.common.models import TimeStampedModel
from apps.pets.models import Pet


class Reminder(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Активно"
        COMPLETED = "completed", "Выполнено"
        CANCELLED = "cancelled", "Отменено"

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="reminders")
    feeding_plan = models.ForeignKey("nutrition.FeedingPlan", on_delete=models.SET_NULL, null=True, blank=True, related_name="reminders")
    event_type = models.CharField(max_length=30, choices=CareEvent.EventType.choices, default=CareEvent.EventType.OTHER)
    completed_event = models.OneToOneField(CareEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name="reminder")
    valid_until = models.DateField(null=True, blank=True)
    is_rabies = models.BooleanField(default=False)
    preparation_days = models.PositiveSmallIntegerField(null=True, blank=True)
    preparation_for = models.OneToOneField("self", on_delete=models.CASCADE, null=True, blank=True, related_name="preparation")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    due_at = models.DateTimeField()
    recurrence_rule = models.CharField(max_length=200, blank=True)
    recurrence_anchor_day = models.PositiveSmallIntegerField(null=True, blank=True)
    series_id = models.UUIDField(default=uuid.uuid4, db_index=True, editable=False)
    color = models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "Выберите цвет в формате #RRGGBB.")])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["due_at"]

