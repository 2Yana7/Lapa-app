from django.db import models

from apps.common.models import TimeStampedModel
from apps.nutrition.models import Food
from apps.pets.models import Pet


class FoodRecommendation(TimeStampedModel):
    class Verdict(models.TextChoices):
        SUITABLE = "suitable", "Подходит"
        CONDITIONAL = "conditional", "Условно подходит"
        UNSUITABLE = "unsuitable", "Не рекомендуется"

    # пусто — анализ корма без питомца: только этикетка, без персональных проверок
    pet = models.ForeignKey(
        Pet, on_delete=models.CASCADE, related_name="recommendations", null=True, blank=True
    )
    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="recommendations")
    score = models.PositiveSmallIntegerField()
    verdict = models.CharField(max_length=20, choices=Verdict.choices)
    explanation = models.TextField()
    rule_results = models.JSONField(default=list)
    score_breakdown = models.JSONField(default=list)
    analysis_report = models.JSONField(default=dict)
    usage_guidance = models.JSONField(default=dict)
    ruleset_version = models.CharField(max_length=100)

    class Meta:
        ordering = ["-created_at"]

