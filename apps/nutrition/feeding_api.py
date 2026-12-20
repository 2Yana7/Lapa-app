import re
from decimal import Decimal

from django.db import transaction
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.pets.models import Pet
from .models import FeedingPlan, Food
from .services.feeding import calculate_ration, sync_feeding_reminders


class RationItemSerializer(serializers.Serializer):
    food_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=["base", "treat"])
    kcal_per_100g = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=Decimal("0.01"), max_value=2000, required=False, allow_null=True)
    share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False)
    grams_per_day = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0, max_value=10000, required=False)
    feeding_purpose = serializers.ChoiceField(choices=Food.FeedingPurpose.values, default="unknown")
    energy_is_estimated = serializers.BooleanField(default=False)


class FeedingPlanSerializer(serializers.ModelSerializer):
    items = RationItemSerializer(many=True, allow_empty=False)
    feeding_times = serializers.ListField(child=serializers.CharField(), allow_empty=False, max_length=12)
    calculation = serializers.SerializerMethodField()

    class Meta:
        model = FeedingPlan
        fields = ["id", "pet", "items", "feeding_times", "reminders_enabled", "calculation", "updated_at"]
        read_only_fields = ["updated_at"]
        extra_kwargs = {"pet": {"validators": []}}

    def get_calculation(self, plan):
        return calculate_ration(plan.pet, plan.items, plan.feeding_times)

    def validate_pet(self, pet):
        if pet.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError("Питомец не принадлежит текущему пользователю.")
        if self.instance and pet.pk != self.instance.pet_id:
            raise serializers.ValidationError("Рацион нельзя перенести другому питомцу.")
        return pet

    def validate_feeding_times(self, values):
        if any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value) for value in values):
            raise serializers.ValidationError("Укажите время в формате ЧЧ:ММ.")
        if len(set(values)) != len(values):
            raise serializers.ValidationError("Время кормления не должно повторяться.")
        return sorted(values)

    def validate(self, attrs):
        pet = attrs.get("pet", getattr(self.instance, "pet", None))
        items = attrs.get("items", getattr(self.instance, "items", []))
        if not 1 <= len(items) <= 10:
            raise serializers.ValidationError({"items": "Добавьте от 1 до 10 продуктов."})
        normalized = []
        for source in items:
            item = dict(source)
            if item.get("food_id"):
                food = Food.objects.filter(pk=item["food_id"], owner=self.context["request"].user).first()
                if not food:
                    raise serializers.ValidationError({"items": "Выбранный корм недоступен."})
                if food.target_species != pet.species:
                    raise serializers.ValidationError({"items": "Вид животного в профиле и у корма не совпадает."})
                item["name"] = str(food)
                item["feeding_purpose"] = food.feeding_purpose
                if not item.get("kcal_per_100g"):
                    item["kcal_per_100g"] = food.energy_kcal_per_100g
                    item["energy_is_estimated"] = food.energy_is_estimated
            if not item.get("name") or not item.get("kcal_per_100g"):
                raise serializers.ValidationError({"items": "У каждого продукта нужны название и ккал на 100 г."})
            if item["role"] == "base":
                if item["feeding_purpose"] != "complete":
                    raise serializers.ValidationError({"items": "В основной рацион можно добавить только полнорационный корм."})
                if not item.get("share_percent"):
                    raise serializers.ValidationError({"items": "Укажите долю калорий основного корма."})
                item["grams_per_day"] = "0"
            else:
                if item["feeding_purpose"] == "complete":
                    raise serializers.ValidationError({"items": "Полнорационный корм добавьте в основной рацион, а не в лакомства."})
                if "grams_per_day" not in item:
                    raise serializers.ValidationError({"items": "Укажите граммы лакомства в сутки."})
                item["share_percent"] = "0"
            normalized.append({key: str(value) if isinstance(value, Decimal) else value for key, value in item.items()})
        base_share = sum((Decimal(item["share_percent"]) for item in normalized if item["role"] == "base"), Decimal(0))
        if base_share != 100:
            raise serializers.ValidationError({"items": "Доли основных кормов должны в сумме давать 100% калорий."})
        calc = calculate_ration(pet, normalized, attrs.get("feeding_times", getattr(self.instance, "feeding_times", [])))
        if calc["base_kcal"] <= 0:
            raise serializers.ValidationError({"items": "Уменьшите лакомства: для основного корма не осталось калорий."})
        attrs["items"] = normalized
        return attrs


class FeedingPlanViewSet(viewsets.ModelViewSet):
    serializer_class = FeedingPlanSerializer
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        result = FeedingPlan.objects.filter(pet__owner=self.request.user).select_related("pet")
        if self.request.query_params.get("pet"):
            result = result.filter(pet_id=self.request.query_params["pet"])
        return result

    @action(detail=False, methods=["put"])
    @transaction.atomic
    def current(self, request):
        pet = serializers.PrimaryKeyRelatedField(queryset=Pet.objects.filter(owner=request.user)).run_validation(request.data.get("pet"))
        Pet.objects.select_for_update().get(pk=pet.pk)
        instance = FeedingPlan.objects.filter(pet=pet).first()
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = serializer.save()
        sync_feeding_reminders(plan)
        return Response(self.get_serializer(plan).data)

    @transaction.atomic
    def perform_create(self, serializer):
        pet = serializer.validated_data["pet"]
        Pet.objects.select_for_update().get(pk=pet.pk)
        if FeedingPlan.objects.filter(pet=pet).exists():
            raise serializers.ValidationError("У питомца уже есть рацион. Измените текущий.")
        sync_feeding_reminders(serializer.save())

    @transaction.atomic
    def perform_update(self, serializer):
        Pet.objects.select_for_update().get(pk=serializer.instance.pet_id)
        sync_feeding_reminders(serializer.save())

    @transaction.atomic
    def perform_destroy(self, instance):
        Pet.objects.select_for_update().get(pk=instance.pet_id)
        instance.reminders.filter(status="active").update(status="cancelled")
        instance.delete()
