from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CODE_LIFETIME, EmailVerification, PasswordResetCode, AccountPrivacy
from .privacy import document, registration_ready, touch


User = get_user_model()


class EmailThrottle(AnonRateThrottle):
    # письма — внешний ресурс: ограничиваем и регистрацию, и повторную отправку
    scope = "email"


class LoginThrottle(AnonRateThrottle):
    scope = "auth"


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    email = serializers.EmailField()
    data_consent = serializers.BooleanField(write_only=True)
    consent_version = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if not registration_ready(self.context.get("request")):
            raise serializers.ValidationError("Регистрация временно закрыта: документы об обработке данных готовятся.")
        if not attrs["data_consent"] or attrs["consent_version"] != document()["version"]:
            raise serializers.ValidationError("Ознакомьтесь с актуальными условиями и подтвердите согласие.")
        return attrs

    class Meta:
        model = User
        fields = ["username", "email", "password", "data_consent", "consent_version"]

    def create(self, validated_data):
        # до подтверждения почты аккаунт неактивен: войти нельзя
        validated_data.pop("data_consent")
        version = validated_data.pop("consent_version")
        user = User.objects.create_user(**validated_data, is_active=False)
        from django.utils import timezone
        AccountPrivacy.objects.create(user=user, consent_version=version, consent_at=timezone.now(), consent_snapshot=document())
        return user

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError(
                "Пользователь с таким именем уже существует."
            )
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Эта почта уже зарегистрирована.")
        return value.lower()


class PublicAuthView(APIView):
    permission_classes = [AllowAny]
    # переданный JWT не должен позволять обойти анонимный лимит писем/входа
    authentication_classes = []


class RegisterView(PublicAuthView):
    throttle_classes = [EmailThrottle]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
                code = _send_code(user)
        except (SMTPException, OSError):
            return _mail_unavailable()
        return Response(
            _verification_payload(user, code),
            status=status.HTTP_201_CREATED,
        )


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)


class LoginView(PublicAuthView):
    throttle_classes = [LoginThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data["username"].strip()
        # сохраняем вход по логину и добавляем вход по однозначно найденной почте
        candidates = list(User.objects.filter(email__iexact=identifier)[:2]) if "@" in identifier else []
        if len(candidates) == 1:
            serializer.validated_data["username"] = candidates[0].username
        user = authenticate(request=request, **serializer.validated_data)
        if user is None:
            # authenticate() не пускает неактивных; отличаем «не подтвердил
            # почту» от неверного пароля, только если пароль верный
            pending = User.objects.filter(
                username=serializer.validated_data["username"], is_active=False
            ).first()
            if (pending and hasattr(pending, "email_verification")
                    and pending.check_password(serializer.validated_data["password"])):
                return Response(
                    {
                        "detail": "Подтвердите почту: введите код из письма.",
                        **_verification_payload(pending),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(
                {"detail": "Неверное имя пользователя или пароль."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(_session_payload(user))


class VerifyEmailView(PublicAuthView):
    throttle_classes = [LoginThrottle]

    def post(self, request):
        with transaction.atomic():
            # блокировка аккаунта сериализует проверку и повторную отправку:
            # один код не может выдать две сессии при одновременных запросах
            user = User.objects.select_for_update().filter(
                username=str(request.data.get("username", "")), is_active=False
            ).first()
            verification = getattr(user, "email_verification", None) if user else None
            if verification is None or not verification.matches(str(request.data.get("code", ""))):
                return Response(
                    {"detail": "Неверный или устаревший код. Запросите новый."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.is_active = True
            user.save(update_fields=["is_active"])
            verification.delete()
        return Response(_session_payload(user))


class ResendCodeView(PublicAuthView):
    throttle_classes = [EmailThrottle]

    def post(self, request):
        code = None
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().filter(
                    username=str(request.data.get("username", "")), is_active=False
                ).first()
                verification = getattr(user, "email_verification", None) if user else None
                if verification is not None and not verification.can_resend():
                    return Response(
                        {"detail": "Код уже отправлен, повторить можно через минуту."},
                        status=status.HTTP_429_TOO_MANY_REQUESTS,
                        headers={"Retry-After": "60"},
                    )
                if verification is not None:
                    code = _send_code(user)
        except (SMTPException, OSError):
            return _mail_unavailable()
        payload = {"detail": "Если аккаунт ждёт подтверждения, мы отправили новый код."}
        if code is not None and _show_code_in_local_demo():
            payload["demo_code"] = code
        return Response(payload)


class MeView(APIView):
    def get(self, request):
        return Response({"username": request.user.username, "email": request.user.email})


class RequestPasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class RequestPasswordResetView(PublicAuthView):
    throttle_classes = [EmailThrottle]

    def post(self, request):
        serializer = RequestPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                users = list(User.objects.select_for_update().filter(
                    email__iexact=serializer.validated_data["email"], is_active=True,
                )[:2])
                user = users[0] if len(users) == 1 else None
                if user and user.has_usable_password():
                    previous = PasswordResetCode.objects.filter(user=user).first()
                    if previous is None or previous.can_resend():
                        code = PasswordResetCode.issue(user)
                        _deliver_mail(
                            subject=f"Лапа: код восстановления {code}",
                            message=(f"Здравствуйте, {user.username}!\n\n"
                                     f"Код восстановления пароля: {code}\n"
                                     "Введите эти 6 цифр на сайте и задайте новый пароль.\n"
                                     "Код действует 10 минут и используется один раз.\n\n"
                                     "Если вы не запрашивали смену пароля, проигнорируйте письмо."),
                            from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[user.email],
                        )
        except (SMTPException, OSError):
            return _mail_unavailable()
        # одинаковый ответ для существующей и неизвестной почты
        return Response({"detail": "Если почта зарегистрирована, мы отправили код восстановления. Повторный запрос доступен через минуту."})


class ConfirmPasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^[0-9]{6}$", max_length=6, trim_whitespace=True,
                                  error_messages={"invalid": "Введите 6 цифр из письма."})
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ConfirmPasswordResetView(PublicAuthView):
    throttle_classes = [LoginThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = ConfirmPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        users = list(User.objects.select_for_update().filter(
            email__iexact=serializer.validated_data["email"], is_active=True,
        )[:2])
        user = users[0] if len(users) == 1 else None
        reset = PasswordResetCode.objects.filter(user=user).first() if user else None
        if not reset or not user.has_usable_password() or not reset.matches(user, serializer.validated_data["code"]):
            # ответ вместо исключения сохраняет счётчик неверных попыток
            return Response({"code": ["Код неверный или устарел. Запросите новый."]}, status=status.HTTP_400_BAD_REQUEST)
        password = serializer.validated_data["password"]
        try:
            validate_password(password, user)
        except ValidationError as error:
            return Response({"password": error.messages}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)
        user.save(update_fields=["password"])
        reset.delete()
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

        for session in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=session)
        return Response({"detail": "Пароль изменён. Войдите с новым паролем или почтой."})


def _mail_unavailable():
    return Response(
        {"detail": "Не удалось отправить письмо. Попробуйте ещё раз чуть позже."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def _deliver_mail(**kwargs):
    if send_mail(**kwargs, fail_silently=False) != 1:
        raise SMTPException("Mail backend did not accept the message")


def _send_code(user):
    code = EmailVerification.issue(user)
    minutes = int(CODE_LIFETIME.total_seconds() // 60)
    _deliver_mail(
        subject=f"Лапа: код подтверждения {code}",
        message=(
            f"Здравствуйте, {user.username}!\n\n"
            f"Код подтверждения почты: {code}\n"
            f"Он действует {minutes} минут.\n\n"
            "Если вы не регистрировались в Лапе, просто удалите это письмо."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
    return code


def _verification_payload(user, code=None):
    payload = {
        "verification_required": True,
        "username": user.username,
        "email": _mask_email(user.email),
    }
    # в локальной версии почта выводится в консоль. Для демонстрации проекта
    # показываем тот же код на экране, но никогда не делаем этого в продакшене
    if code is not None and _show_code_in_local_demo():
        payload["demo_code"] = code
    return payload


def _show_code_in_local_demo():
    return (
        settings.DEBUG
        and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
    )


def _mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:2]}***@{domain}" if domain else email


def _session_payload(user):
    touch(user)
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "username": user.username,
    }

