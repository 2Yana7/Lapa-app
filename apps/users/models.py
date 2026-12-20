import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.common.models import TimeStampedModel

CODE_LIFETIME = timedelta(minutes=30)
MAX_ATTEMPTS = 5
RESEND_COOLDOWN = timedelta(seconds=60)


class EmailVerification(TimeStampedModel):
    """Код подтверждения почты. Хранится только хеш: утечка базы не даёт
    подтвердить чужой аккаунт."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_verification"
    )
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField()

    @classmethod
    def issue(cls, user) -> str:
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = timezone.now()
        cls.objects.update_or_create(
            user=user,
            defaults={
                "code_hash": _hash(code),
                "expires_at": now + CODE_LIFETIME,
                "attempts": 0,
                "sent_at": now,
            },
        )
        return code

    def can_resend(self) -> bool:
        return timezone.now() >= self.sent_at + RESEND_COOLDOWN

    def matches(self, code: str) -> bool:
        if self.attempts >= MAX_ATTEMPTS or timezone.now() > self.expires_at:
            return False
        self.attempts += 1
        self.save(update_fields=["attempts", "updated_at"])
        code = code.strip()
        # до обновления коды хешировались SHA-256. Они действуют ещё 30 минут
        return (secrets.compare_digest(self.code_hash, _hash(code))
                or secrets.compare_digest(self.code_hash, hashlib.sha256(code.encode()).hexdigest()))


def _hash(code: str) -> str:
    return salted_hmac("petcare.email-verification", code, algorithm="sha256").hexdigest()


RESET_CODE_LIFETIME = timedelta(minutes=10)


class PasswordResetCode(TimeStampedModel):
    """одноразовый код сброса, привязанный к аккаунту и текущему паролю"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="password_reset_code"
    )
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField()

    @staticmethod
    def _hash(user, code):
        return salted_hmac(
            "petcare.password-reset", f"{user.pk}:{user.password}:{code}", algorithm="sha256"
        ).hexdigest()

    @classmethod
    def issue(cls, user):
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = timezone.now()
        cls.objects.update_or_create(user=user, defaults={
            "code_hash": cls._hash(user, code), "expires_at": now + RESET_CODE_LIFETIME,
            "attempts": 0, "sent_at": now,
        })
        return code

    def can_resend(self):
        return timezone.now() >= self.sent_at + RESEND_COOLDOWN

    def matches(self, user, code):
        if self.attempts >= MAX_ATTEMPTS or timezone.now() >= self.expires_at:
            return False
        self.attempts += 1
        self.save(update_fields=["attempts", "updated_at"])
        return secrets.compare_digest(self.code_hash, self._hash(user, code))


class AccountPrivacy(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="privacy")
    consent_version = models.CharField(max_length=60, blank=True)
    consent_at = models.DateTimeField(null=True, blank=True)
    consent_snapshot = models.JSONField(default=dict)
    last_seen_at = models.DateTimeField(default=timezone.now)
    warned_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)
