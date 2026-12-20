from rest_framework import mixins, serializers, viewsets

from apps.nutrition.api import FoodSerializer

from .models import FoodRecommendation


class AnalysisListSerializer(serializers.ModelSerializer):
    food = serializers.SerializerMethodField()
    pet = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    tone = serializers.SerializerMethodField()

    class Meta:
        model = FoodRecommendation
        fields = ["id", "created_at", "food", "pet", "title", "tone", "verdict"]

    def get_food(self, obj):
        return {"id": obj.food_id, "name": obj.food.name, "brand": obj.food.brand}

    def get_pet(self, obj):
        return (
            {
                "id": obj.pet_id,
                "name": obj.pet.name,
                "species": obj.pet.species,
            }
            if obj.pet_id
            else None
        )

    def get_title(self, obj):
        return obj.analysis_report.get("title", "")

    def get_tone(self, obj):
        return obj.analysis_report.get("tone", "neutral")


class AnalysisDetailSerializer(AnalysisListSerializer):
    food = FoodSerializer(read_only=True)

    class Meta(AnalysisListSerializer.Meta):
        fields = AnalysisListSerializer.Meta.fields + [
            "score",
            "explanation",
            "rule_results",
            "score_breakdown",
            "analysis_report",
            "usage_guidance",
            "ruleset_version",
        ]


class AnalysisViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """История анализов кормов пользователя — с питомцем и без."""

    def get_queryset(self):
        return (
            FoodRecommendation.objects.filter(food__owner=self.request.user)
            .select_related("food", "pet")
            .prefetch_related("food__ingredients")
        )

    def get_serializer_class(self):
        return AnalysisDetailSerializer if self.action == "retrieve" else AnalysisListSerializer
