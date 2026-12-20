from django.db import models
from django.core.validators import RegexValidator

from apps.common.models import TimeStampedModel
from apps.pets.models import Pet


class CareEvent(TimeStampedModel):
    class EventType(models.TextChoices):
        VACCINATION = "vaccination", "Прививка"
        PARASITE_TREATMENT = "parasite_treatment", "Обработка от паразитов"
        MEDICATION = "medication", "Приём лекарства"
        VET_VISIT = "vet_visit", "Визит к ветеринару"
        FEEDING = "feeding", "Кормление"
        ACTIVITY = "activity", "Активность"
        OTHER = "other", "Другое"

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="care_events")
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    occurred_at = models.DateTimeField()
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    series_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)
    color = models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "Выберите цвет в формате #RRGGBB.")])

    class Meta:
        ordering = ["-occurred_at"]

