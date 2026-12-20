from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response


@transaction.atomic
def create_for_pets(view, request):
    field = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1, max_length=50)
    pets = field.run_validation(request.data.get("pets"))
    if len(set(pets)) != len(pets):
        raise serializers.ValidationError({"pets": "Питомец указан несколько раз."})
    data = dict(request.data)
    data.pop("pets", None)
    # проверяем весь набор до создания записей. Ошибка откатывает весь набор
    validated = []
    for pet_id in pets:
        serializer = view.get_serializer(data={**data, "pet": pet_id})
        serializer.is_valid(raise_exception=True)
        validated.append(serializer)
    for serializer in validated:
        view.perform_create(serializer)
    return Response([serializer.data for serializer in validated], status=status.HTTP_201_CREATED)
