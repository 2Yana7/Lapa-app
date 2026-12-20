from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel


class Pet(TimeStampedModel):
    class Species(models.TextChoices):
        CAT = "cat", "Кошка"
        DOG = "dog", "Собака"

    class Sex(models.TextChoices):
        MALE = "male", "Самец"
        FEMALE = "female", "Самка"

    class ActivityLevel(models.TextChoices):
        LOW = "low", "Низкая"
        NORMAL = "normal", "Средняя"
        HIGH = "high", "Высокая"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pets",
    )
    name = models.CharField(max_length=100)
    species = models.CharField(max_length=10, choices=Species.choices)
    breed = models.CharField(max_length=150, blank=True)
    birth_date = models.DateField()
    sex = models.CharField(max_length=10, choices=Sex.choices)
    current_weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    weight_goal_min_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    weight_goal_max_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    weight_goal_start_kg = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    activity_level = models.CharField(
        max_length=10,
        choices=ActivityLevel.choices,
        default=ActivityLevel.NORMAL,
    )
    is_neutered = models.BooleanField(default=False)
    # уменьшенный data URL хранится вместе с профилем и не публикуется через
    # открытый /media/. Для небольшого учебного проекта это безопаснее и
    # проще резервируется вместе с PostgreSQL
    avatar = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Allergy(TimeStampedModel):
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="allergies")
    name = models.CharField(max_length=150)
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pet", "name"], name="unique_pet_allergy")
        ]


class ChronicCondition(TimeStampedModel):
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="conditions")
    name = models.CharField(max_length=150)
    diagnosed_at = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)


class WeightRecord(TimeStampedModel):
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="weight_records")
    is_initial = models.BooleanField(default=False)
    measured_at = models.DateTimeField()
    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-measured_at"]
        constraints = [
            models.UniqueConstraint(fields=["pet"], condition=models.Q(is_initial=True), name="one_initial_weight_per_pet"),
        ]

