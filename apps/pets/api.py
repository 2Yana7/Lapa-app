import base64
import io
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from PIL import Image, ImageOps

from .models import Allergy, ChronicCondition, Pet, WeightRecord
from .services.energy import estimate_daily_energy


class AllergySerializer(serializers.ModelSerializer):
    class Meta:
        model = Allergy
        fields = ["id", "name", "notes"]


class ChronicConditionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChronicCondition
        fields = ["id", "name", "diagnosed_at", "notes"]


class PetSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()
    allergies = AllergySerializer(many=True, read_only=True)
    conditions = ChronicConditionSerializer(many=True, read_only=True)
    allergies_input = serializers.ListField(
        child=serializers.CharField(max_length=150),
        write_only=True,
        required=False,
    )
    conditions_input = serializers.ListField(
        child=serializers.CharField(max_length=150),
        write_only=True,
        required=False,
    )

    class Meta:
        model = Pet
        fields = [
            "id",
            "name",
            "species",
            "breed",
            "birth_date",
            "sex",
            "current_weight_kg",
            "weight_goal_min_kg",
            "weight_goal_max_kg",
            "weight_goal_start_kg",
            "activity_level",
            "is_neutered",
            "avatar_url",
            "notes",
            "allergies",
            "conditions",
            "allergies_input",
            "conditions_input",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "created_at", "updated_at", "weight_goal_min_kg", "weight_goal_max_kg", "weight_goal_start_kg",
        ]

    def get_avatar_url(self, pet):
        return pet.avatar or None

    @transaction.atomic
    def create(self, validated_data):
        allergy_names = validated_data.pop("allergies_input", [])
        condition_names = validated_data.pop("conditions_input", [])
        pet = super().create(validated_data)
        pet.weight_records.create(measured_at=pet.created_at, weight_kg=pet.current_weight_kg, is_initial=True)
        self._replace_related_data(pet, allergy_names, condition_names)
        return pet

    @transaction.atomic
    def update(self, instance, validated_data):
        # оба способа записи блокируют профиль питомца перед сохранением измерения
        instance = Pet.objects.select_for_update().get(pk=instance.pk)
        previous_weight = instance.current_weight_kg
        allergy_names = validated_data.pop("allergies_input", None)
        condition_names = validated_data.pop("conditions_input", None)
        pet = super().update(instance, validated_data)
        if previous_weight != pet.current_weight_kg:
            pet.weight_records.create(measured_at=timezone.now(), weight_kg=pet.current_weight_kg)
        self._replace_related_data(pet, allergy_names, condition_names)
        return pet

    @staticmethod
    def _replace_related_data(pet, allergy_names, condition_names):
        if allergy_names is not None:
            pet.allergies.all().delete()
            Allergy.objects.bulk_create(
                Allergy(pet=pet, name=name.strip())
                for name in dict.fromkeys(allergy_names)
                if name.strip()
            )

        if condition_names is not None:
            pet.conditions.all().delete()
            ChronicCondition.objects.bulk_create(
                ChronicCondition(pet=pet, name=name.strip())
                for name in dict.fromkeys(condition_names)
                if name.strip()
            )

    def validate_birth_date(self, value):
        if value > date.today():
            raise serializers.ValidationError(
                "Дата рождения не может находиться в будущем."
            )
        return value


class WeightGoalSerializer(serializers.Serializer):
    weight_goal_min_kg = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0.01"), allow_null=True,
    )
    weight_goal_max_kg = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0.01"), allow_null=True,
    )
    weight_goal_start_kg = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True, allow_null=True)

    def validate(self, attrs):
        lower = attrs["weight_goal_min_kg"]
        upper = attrs["weight_goal_max_kg"]
        if (lower is None) != (upper is None):
            raise serializers.ValidationError("Укажите обе границы диапазона.")
        if lower is not None and upper is not None and lower > upper:
            raise serializers.ValidationError("Минимальный вес должен быть не больше максимального.")
        return attrs


class PetViewSet(viewsets.ModelViewSet):
    serializer_class = PetSerializer

    def get_queryset(self):
        return Pet.objects.filter(owner=self.request.user).prefetch_related(
            "allergies", "conditions"
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser])
    def avatar(self, request, pk=None):
        pet = self.get_object()
        upload = serializers.ImageField().run_validation(request.FILES.get("avatar"))
        if upload.size > 5 * 1024 * 1024:
            raise serializers.ValidationError({"avatar": "Размер фотографии не должен превышать 5 МБ."})

        picture = ImageOps.exif_transpose(Image.open(upload))
        if picture.width * picture.height > 40_000_000:
            raise serializers.ValidationError({"avatar": "У фотографии слишком большое разрешение."})
        picture.thumbnail((720, 720))
        if picture.mode != "RGB":
            background = Image.new("RGB", picture.size, "white")
            if "A" in picture.getbands():
                background.paste(picture, mask=picture.getchannel("A"))
            else:
                background.paste(picture)
            picture = background

        output = io.BytesIO()
        picture.save(output, format="JPEG", quality=82, optimize=True)
        encoded = base64.b64encode(output.getvalue()).decode("ascii")
        pet.avatar = f"data:image/jpeg;base64,{encoded}"
        pet.save(update_fields=["avatar", "updated_at"])
        return Response(self.get_serializer(pet).data)

    @action(detail=True, methods=["put"], url_path="weight-goal")
    @transaction.atomic
    def weight_goal(self, request, pk=None):
        pet = Pet.objects.select_for_update().get(pk=self.get_object().pk)
        goal = WeightGoalSerializer(data=request.data)
        goal.is_valid(raise_exception=True)
        minimum = goal.validated_data["weight_goal_min_kg"]
        if minimum is None:
            pet.weight_goal_start_kg = None
        elif pet.weight_goal_start_kg is None:
            pet.weight_goal_start_kg = pet.current_weight_kg
        for field, value in goal.validated_data.items():
            setattr(pet, field, value)
        pet.save(update_fields=[*goal.validated_data, "weight_goal_start_kg", "updated_at"])
        return Response(WeightGoalSerializer(pet).data)

    @action(detail=True, methods=["get"])
    def energy(self, request, pk=None):
        pet = self.get_object()
        estimate = estimate_daily_energy(pet)
        return Response(estimate.as_dict())


class WeightRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeightRecord
        fields = ["id", "pet", "measured_at", "weight_kg", "notes", "created_at", "is_initial"]
        read_only_fields = ["created_at", "is_initial"]

    def validate(self, attrs):
        record = self.instance
        if record and record.is_initial:
            pet = attrs.get("pet", record.pet)
            measured_at = attrs.get("measured_at", record.measured_at)
            if pet.pk != record.pet_id or measured_at != record.measured_at:
                raise serializers.ValidationError("У начального замера можно исправить вес, сохранив дату и питомца.")
        return attrs

    def validate_pet(self, pet):
        if pet.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError("Питомец не принадлежит текущему пользователю.")
        return pet

    def validate_measured_at(self, value):
        if value > timezone.now():
            raise serializers.ValidationError("Дата измерения не может находиться в будущем.")
        return value


class WeightRecordViewSet(viewsets.ModelViewSet):
    serializer_class = WeightRecordSerializer

    def get_queryset(self):
        queryset = WeightRecord.objects.filter(pet__owner=self.request.user).select_related("pet")
        pet_id = self.request.query_params.get("pet")
        if pet_id:
            queryset = queryset.filter(pet_id=pet_id)
        return queryset.order_by("-measured_at", "-pk")

    @transaction.atomic
    def perform_create(self, serializer):
        pet = Pet.objects.select_for_update().get(pk=serializer.validated_data["pet"].pk)
        record = serializer.save()
        latest = self._latest_measurement(pet)
        if latest.pk == record.pk:
            self._sync_current_weight(pet, latest)

    @transaction.atomic
    def perform_update(self, serializer):
        previous_pet_id = serializer.instance.pet_id
        new_pet_id = getattr(serializer.validated_data.get("pet"), "pk", previous_pet_id)
        pets = list(Pet.objects.select_for_update().filter(pk__in=[previous_pet_id, new_pet_id]).order_by("pk"))
        before = {pet.pk: self._latest_measurement(pet) for pet in pets}
        record = serializer.save()
        for pet in pets:
            latest = self._latest_measurement(pet)
            if latest and (latest.pk == record.pk or getattr(before[pet.pk], "pk", None) == record.pk):
                self._sync_current_weight(pet, latest)

    @transaction.atomic
    def perform_destroy(self, instance):
        if instance.is_initial:
            raise serializers.ValidationError("Начальный замер можно исправить в журнале веса.")
        pet = Pet.objects.select_for_update().get(pk=instance.pet_id)
        was_latest = self._latest_measurement(pet) == instance
        instance.delete()
        if was_latest:
            self._sync_current_weight(pet, self._latest_measurement(pet))

    @staticmethod
    def _latest_measurement(pet):
        return pet.weight_records.order_by("-measured_at", "-pk").first()

    @staticmethod
    def _sync_current_weight(pet, latest):
        # если история опустела, сохраняем последний известный вес профиля:
        # у Pet это обязательное поле и оно всё равно остаётся полезным
        if latest and pet.current_weight_kg != latest.weight_kg:
            pet.current_weight_kg = latest.weight_kg
            pet.save(update_fields=["current_weight_kg", "updated_at"])

