from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from apps.pets.models import Pet
from apps.recommendations.models import FoodRecommendation
from apps.recommendations.services.rules import evaluate_food, evaluate_food_general

from .models import Food, Ingredient
from .services.classifier import IngredientClassifier
from .services.energy_estimate import estimate_energy_kcal_per_100g
from .services.ingredients import normalize_ingredient, parse_food_label
from .services.label_reader import read_label, read_label_text, read_product_page
from .services.llm_providers import LabelImage, ProviderError, ProviderNotConfigured
from .services.web_import import FoodPageImportError, import_food_page


LABEL_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
LABEL_TEXT_MAX_CHARS = 20000


class LabelReadThrottle(UserRateThrottle):
    scope = "label_read"


class IngredientSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source="get_predicted_category_display",
        read_only=True,
    )

    class Meta:
        model = Ingredient
        fields = [
            "id",
            "raw_name",
            "normalized_name",
            "position",
            "predicted_category",
            "category_name",
            "confidence",
            "model_version",
        ]


class FoodSerializer(serializers.ModelSerializer):
    ingredients = IngredientSerializer(many=True, read_only=True)

    class Meta:
        model = Food
        fields = [
            "id",
            "name",
            "brand",
            "is_favorite",
            "target_species",
            "composition_text",
            "life_stage",
            "is_for_neutered",
            "target_size",
            "dietary_profile",
            "additives_text",
            "declared_nutrients",
            "feeding_purpose",
            "food_form",
            "energy_kcal_per_100g",
            "energy_is_estimated",
            "source_url",
            "source_title",
            "source_retrieved_at",
            "ingredients",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "is_favorite",
            "ingredients",
            "additives_text",
            "declared_nutrients",
            "energy_is_estimated",
            "source_retrieved_at",
            "created_at",
            "updated_at",
        ]


class FoodRecommendationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodRecommendation
        fields = [
            "id",
            "pet",
            "food",
            "score",
            "verdict",
            "explanation",
            "rule_results",
            "score_breakdown",
            "analysis_report",
            "usage_guidance",
            "ruleset_version",
            "created_at",
        ]


class FoodViewSet(viewsets.ModelViewSet):
    serializer_class = FoodSerializer

    def get_queryset(self):
        result = Food.objects.filter(owner=self.request.user).prefetch_related(
            "ingredients"
        )
        if self.request.query_params.get("favorites") in {"1", "true"}:
            result = result.filter(is_favorite=True)
        return result

    @action(detail=True, methods=["put"])
    def favorite(self, request, pk=None):
        food = self.get_object()
        value = serializers.BooleanField().run_validation(request.data.get("is_favorite"))
        food.is_favorite = value
        food.save(update_fields=["is_favorite", "updated_at"])
        return Response({"id": food.pk, "is_favorite": food.is_favorite})

    def perform_create(self, serializer):
        source_url = serializer.validated_data.get("source_url", "")
        serializer.save(
            owner=self.request.user,
            source_retrieved_at=timezone.now() if source_url else None,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="import-url",
        throttle_classes=[LabelReadThrottle],
    )
    def import_url(self, request):
        try:
            page = import_food_page(request.data.get("url", ""))
        except FoodPageImportError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # карточку разбирает нейросеть; если она не настроена или не
        # справилась — остаётся разбор правилами (web_import)
        if page.page_text:
            try:
                return Response(read_product_page(page))
            except ProviderError:
                pass

        return Response(page.as_dict())

    @action(detail=False, methods=["post"], url_path="read-label-text")
    def read_label_text(self, request):
        text = str(request.data.get("text", ""))[:LABEL_TEXT_MAX_CHARS]
        draft = read_label_text(text) if text.strip() else None
        if draft is None:
            return Response(
                {"detail": "Текст этикетки не разобрался — отправьте фото.", "fallback": True},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        return Response(draft)

    @action(
        detail=False,
        methods=["post"],
        url_path="read-label",
        parser_classes=[MultiPartParser],
        throttle_classes=[LabelReadThrottle],
    )
    def read_label(self, request):
        files = request.FILES.getlist("images")
        if not files:
            return Response(
                {"detail": "Прикрепите хотя бы одно фото этикетки."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(files) > settings.LABEL_MAX_IMAGES:
            return Response(
                {"detail": f"Не больше {settings.LABEL_MAX_IMAGES} фото за раз."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        images = []
        for upload in files:
            if upload.content_type not in LABEL_IMAGE_TYPES:
                return Response(
                    {"detail": "Поддерживаются только JPEG, PNG и WebP."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if upload.size > settings.LABEL_MAX_IMAGE_BYTES:
                return Response(
                    {"detail": "Фото слишком большое — сожмите его до 5 МБ."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            images.append(LabelImage(data=upload.read(), media_type=upload.content_type))

        try:
            draft = read_label(images)
        except ProviderNotConfigured:
            return Response(
                {"detail": "Чтение этикеток не настроено на сервере."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ProviderError:
            return Response(
                {"detail": "Не удалось прочитать этикетку. Попробуйте более чёткое фото или введите состав вручную."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(draft)

    @action(detail=True, methods=["post"])
    def analyze(self, request, pk=None):
        food = self.get_object()
        pet = self._get_pet(request.data.get("pet"))

        try:
            recommendation = self._analyze(food, pet)
        except FileNotFoundError as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            FoodRecommendationSerializer(recommendation).data,
            status=status.HTTP_201_CREATED,
        )

    def _get_pet(self, pet_id):
        if pet_id in (None, ""):
            return None
        try:
            return Pet.objects.prefetch_related("allergies", "conditions").get(
                id=pet_id,
                owner=self.request.user,
            )
        except Pet.DoesNotExist as error:
            raise serializers.ValidationError(
                {"pet": "Питомец не найден."}
            ) from error

    @staticmethod
    @transaction.atomic
    def _analyze(food, pet):
        model_path = settings.BASE_DIR / "models" / "ingredient_classifier.joblib"
        classifier = IngredientClassifier(model_path)
        parsed_label = parse_food_label(food.composition_text)

        food.additives_text = parsed_label.additives_text
        food.declared_nutrients = parsed_label.nutrients
        energy = parsed_label.nutrients.get("energy")
        if (
            food.energy_kcal_per_100g is None
            and energy
            and energy.get("unit", "").replace(" ", "") == "ккал/100г"
        ):
            food.energy_kcal_per_100g = Decimal(str(energy["value"]))
        if food.energy_kcal_per_100g is None:
            estimated = estimate_energy_kcal_per_100g(parsed_label.nutrients)
            if estimated is not None:
                food.energy_kcal_per_100g = Decimal(str(estimated))
                food.energy_is_estimated = True

        food.save(
            update_fields=[
                "additives_text",
                "declared_nutrients",
                "energy_kcal_per_100g",
                "energy_is_estimated",
                "updated_at",
            ]
        )

        food.ingredients.all().delete()

        for position, raw_name in enumerate(parsed_label.ingredients, start=1):
            normalized_name = normalize_ingredient(raw_name)
            classification = classifier.classify(normalized_name)

            Ingredient.objects.create(
                food=food,
                raw_name=raw_name,
                normalized_name=normalized_name,
                position=position,
                predicted_category=classification.category,
                confidence=classification.confidence,
                model_version=classifier.version,
            )

        result = evaluate_food(pet, food) if pet else evaluate_food_general(food)
        return FoodRecommendation.objects.create(
            pet=pet,
            food=food,
            score=result.score,
            verdict=result.verdict,
            explanation=result.explanation,
            rule_results=[rule.as_dict() for rule in result.rules],
            score_breakdown=result.score_breakdown,
            analysis_report=result.analysis_report,
            usage_guidance=result.usage_guidance,
            ruleset_version="rules-7.0",
        )

