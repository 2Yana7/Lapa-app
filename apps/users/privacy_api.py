from django.db import transaction
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from .api import PublicAuthView, LoginThrottle
from .privacy import document, registration_ready, erase

class PrivacyDocumentView(PublicAuthView):
    def get(self, request):
        data = document()
        data["ready"] = registration_ready(request)
        return Response(data)

class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
    confirm = serializers.BooleanField()

class DeleteAccountView(APIView):
    throttle_classes = [LoginThrottle]
    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if not serializer.validated_data["confirm"] or not user.check_password(serializer.validated_data["password"]):
                raise serializers.ValidationError({"detail": "Подтвердите удаление и введите текущий пароль."})
            if user.is_staff or user.is_superuser:
                raise serializers.ValidationError({"detail": "Служебный аккаунт удаляется администратором."})
            erase(user)
        return Response(status=204)
