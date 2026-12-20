from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.care.api import CareEventSerializer
from apps.care.models import CareEvent
from apps.pets.models import Pet
from apps.care.batch import create_for_pets

from .models import Reminder
from .scheduling import cancel_series, create_following, deletion_scope, recurrence_interval, sync_preparation


class ReminderSerializer(serializers.ModelSerializer):
    preparation_days = serializers.IntegerField(min_value=1, max_value=365, allow_null=True, required=False)
    def validate_recurrence_rule(self, value):
        if value and not recurrence_interval(value):
            raise serializers.ValidationError("Введите корректный интервал повтора.")
        return value

    class Meta:
        model = Reminder
        fields = [
            "id",
            "pet",
            "event_type",
            "title",
            "description",
            "due_at",
            "valid_until",
            "is_rabies",
            "preparation_days",
            "preparation_for",
            "recurrence_rule",
            "feeding_plan",
            "series_id",
            "color",
            "status",
            "created_at",
        ]
        read_only_fields = ["created_at", "preparation_for", "series_id", "feeding_plan"]

    def validate(self, attrs):
        if self.instance and self.instance.feeding_plan_id:
            raise serializers.ValidationError("Измените расписание в разделе «Питание».")
        if self.instance and self.instance.preparation_for_id:
            raise serializers.ValidationError("Измените подготовку в записи о прививке.")
        kind = attrs.get("event_type", getattr(self.instance, "event_type", None))
        rabies = attrs.get("is_rabies", getattr(self.instance, "is_rabies", False))
        if kind != CareEvent.EventType.VACCINATION:
            attrs.update(is_rabies=False, preparation_days=None, valid_until=None)
        elif not rabies:
            attrs["preparation_days"] = None
        return attrs

    def validate_pet(self, pet):
        if pet.owner_id != self.context["request"].user.id:
            raise serializers.ValidationError(
                "Питомец не принадлежит текущему пользователю."
            )
        return pet


class CompleteReminderSerializer(serializers.Serializer):
    occurred_at = serializers.DateTimeField(required=False)

    def validate_occurred_at(self, value):
        if value > timezone.now():
            raise serializers.ValidationError("Дата выполнения не может быть в будущем.")
        return value


class ReminderViewSet(viewsets.ModelViewSet):
    serializer_class = ReminderSerializer

    @action(detail=False, methods=["post"])
    def batch(self, request):
        return create_for_pets(self, request)

    @transaction.atomic
    def perform_create(self, serializer):
        due_at = serializer.validated_data["due_at"]
        sync_preparation(serializer.save(recurrence_anchor_day=timezone.localtime(due_at).day))

    @transaction.atomic
    def perform_update(self, serializer):
        reminder = Reminder.objects.select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = reminder
        due_at = serializer.validated_data.get("due_at", reminder.due_at)
        anchor = reminder.recurrence_anchor_day
        if timezone.localdate(due_at) != timezone.localdate(reminder.due_at):
            anchor = timezone.localtime(due_at).day
        sync_preparation(serializer.save(recurrence_anchor_day=anchor))

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        candidate = self.get_object()
        if candidate.feeding_plan_id:
            Pet.objects.select_for_update().get(pk=candidate.pet_id)
        reminder = Reminder.objects.select_for_update().get(pk=candidate.pk)
        scope = deletion_scope(request.data)
        if reminder.status == Reminder.Status.COMPLETED:
            raise serializers.ValidationError("Это событие уже выполнено.")
        if reminder.status == Reminder.Status.CANCELLED:
            return Response({"status": reminder.status})
        if scope == "future":
            cancel_series(reminder.series_id, reminder.pet_id)
            return Response({"status": Reminder.Status.CANCELLED})
        reminder.status = Reminder.Status.CANCELLED
        reminder.save(update_fields=["status", "updated_at"])
        Reminder.objects.filter(preparation_for=reminder, status=Reminder.Status.ACTIVE).update(
            status=Reminder.Status.CANCELLED, updated_at=timezone.now(),
        )
        create_following(reminder, reminder.due_at)
        return Response({"status": reminder.status})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def complete(self, request, pk=None):
        candidate = self.get_object()
        if candidate.feeding_plan_id:
            Pet.objects.select_for_update().get(pk=candidate.pet_id)
        reminder = Reminder.objects.select_for_update().get(pk=candidate.pk)
        if reminder.status == Reminder.Status.COMPLETED:
            return Response({
                "event": CareEventSerializer(reminder.completed_event).data if reminder.completed_event_id else None,
            })
        if reminder.status != Reminder.Status.ACTIVE:
            raise serializers.ValidationError("Отмечать выполненными можно только активные дела.")

        completion = CompleteReminderSerializer(data=request.data)
        completion.is_valid(raise_exception=True)
        actual_time = completion.validated_data.get("occurred_at") or timezone.now()
        event = CareEvent.objects.create(
            pet_id=reminder.pet_id,
            event_type=reminder.event_type,
            occurred_at=actual_time,
            title=reminder.title,
            description=reminder.description,
            series_id=reminder.series_id if reminder.recurrence_rule else None,
            color=reminder.color,
            metadata={
                "is_rabies": reminder.is_rabies,
                "automatic": reminder.preparation_for_id is not None,
                "recurrence_rule": reminder.recurrence_rule,
            },
        )
        reminder.status = Reminder.Status.COMPLETED
        reminder.completed_event = event
        reminder.save(update_fields=["status", "completed_event", "updated_at"])
        Reminder.objects.filter(preparation_for=reminder, status=Reminder.Status.ACTIVE).delete()
        create_following(reminder, actual_time)
        return Response({"event": CareEventSerializer(event).data})

    def get_queryset(self):
        queryset = Reminder.objects.filter(
            pet__owner=self.request.user
        ).select_related("pet")
        status = self.request.query_params.get("status")

        if status:
            queryset = queryset.filter(status=status)

        return queryset

