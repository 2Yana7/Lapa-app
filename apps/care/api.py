from django.db import transaction
import uuid
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import CareEvent
from .batch import create_for_pets
from apps.reminders.models import Reminder
from apps.reminders.scheduling import cancel_series, deletion_scope, next_due_at, recurrence_interval, sync_preparation


class CareEventSerializer(serializers.ModelSerializer):
    recurrence_rule = serializers.CharField(max_length=200, allow_blank=True, required=False, write_only=True)
    preparation_days = serializers.IntegerField(min_value=1, max_value=365, allow_null=True, required=False, write_only=True)
    class Meta:
        model = CareEvent
        fields = [
            "id",
            "pet",
            "event_type",
            "occurred_at",
            "title",
            "description",
            "metadata",
            "series_id",
            "color",
            "recurrence_rule",
            "preparation_days",
            "created_at",
        ]
        read_only_fields = ["created_at", "series_id"]

    @transaction.atomic
    def create(self, validated_data):
        rule = validated_data.pop("recurrence_rule", "")
        preparation_days = validated_data.pop("preparation_days", None)
        if rule:
            validated_data["series_id"] = uuid.uuid4()
            metadata = validated_data.get("metadata", {}).copy()
            metadata["recurrence_rule"] = rule
            validated_data["metadata"] = metadata
        event = super().create(validated_data)
        if rule:
            anchor = timezone.localtime(event.occurred_at).day
            metadata = event.metadata if isinstance(event.metadata, dict) else {}
            rabies = metadata.get("is_rabies") is True and event.event_type == CareEvent.EventType.VACCINATION
            reminder = Reminder.objects.create(
                pet_id=event.pet_id,
                event_type=event.event_type,
                title=event.title,
                description=event.description,
                due_at=next_due_at(event.occurred_at, rule, event.occurred_at, anchor),
                is_rabies=rabies,
                preparation_days=preparation_days if rabies else None,
                recurrence_rule=rule,
                recurrence_anchor_day=anchor,
                series_id=event.series_id,
                color=event.color,
            )
            sync_preparation(reminder)
        return event

    def validate_recurrence_rule(self, rule):
        if self.instance is not None:
            raise serializers.ValidationError("Регулярность можно изменить в запланированной записи.")
        if rule and not recurrence_interval(rule):
            raise serializers.ValidationError("Введите корректный интервал повтора.")
        return rule

    def validate_preparation_days(self, days):
        if self.instance is not None:
            raise serializers.ValidationError("Подготовку можно изменить в запланированной записи.")
        return days

    def validate_pet(self, pet):
        if pet.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError(
                "Питомец не принадлежит текущему пользователю."
            )
        return pet


class CareEventViewSet(viewsets.ModelViewSet):
    serializer_class = CareEventSerializer

    @action(detail=False, methods=["post"])
    def batch(self, request):
        return create_for_pets(self, request)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def remove(self, request, pk=None):
        event = CareEvent.objects.select_for_update().get(pk=self.get_object().pk)
        scope = deletion_scope(request.data)
        if scope == "future" and event.series_id:
            cancel_series(event.series_id, event.pet_id)
        event.delete()
        return Response({"deleted": True})

    def get_queryset(self):
        queryset = CareEvent.objects.filter(
            pet__owner=self.request.user
        ).select_related("pet")
        pet_id = self.request.query_params.get("pet")

        if pet_id:
            queryset = queryset.filter(pet_id=pet_id)

        return queryset

