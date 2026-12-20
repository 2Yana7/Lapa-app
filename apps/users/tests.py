import re
from datetime import timedelta
from smtplib import SMTPException
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import EmailVerification

PAYLOAD = {"username": "anna", "email": "anna@example.com", "password": "safe-pass-123", "data_consent": True, "consent_version": "2026-12-13"}


@override_settings(LEGAL_OPERATOR_NAME="Тест", LEGAL_OPERATOR_ADDRESS="Тестовый адрес", LEGAL_CONTACT_EMAIL="test@example.com", LEGAL_DOCUMENTS_APPROVED=True)
class RegistrationTests(APITestCase):
    def setUp(self):
        cache.clear()

    def _register(self, payload=PAYLOAD):
        return self.client.post(reverse("register"), payload, format="json")

    def _code(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def test_register_sends_code_and_does_not_log_in(self):
        response = self._register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["verification_required"])
        self.assertNotIn("access", response.data)
        self.assertEqual(response.data["email"], "an***@example.com")
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(get_user_model().objects.get(username="anna").is_active)

    @override_settings(
        DEBUG=True,
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
    )
    @mock.patch("apps.users.api.send_mail", return_value=1)
    def test_local_demo_returns_code_for_confirmation_screen(self, _send):
        with mock.patch("apps.users.models.secrets.randbelow", return_value=123456):
            response = self._register()

        self.assertEqual(response.data["demo_code"], "123456")

    def test_login_before_verification_asks_for_code(self):
        self._register()

        response = self.client.post(
            reverse("login"), {"username": "anna", "password": "safe-pass-123", "data_consent": True, "consent_version": "2026-12-13"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(response.data["verification_required"])

    def test_verify_with_code_activates_and_logs_in(self):
        self._register()

        response = self.client.post(
            reverse("verify-email"), {"username": "anna", "code": self._code()}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertTrue(get_user_model().objects.get(username="anna").is_active)
        self.assertFalse(EmailVerification.objects.exists())

    def test_wrong_code_is_rejected_and_attempts_are_limited(self):
        self._register()
        code = self._code()
        wrong = "000000" if code != "000000" else "111111"

        for _ in range(5):
            self.client.post(reverse("verify-email"), {"username": "anna", "code": wrong}, format="json")
        response = self.client.post(reverse("verify-email"), {"username": "anna", "code": code}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_resend_has_cooldown(self):
        self._register()

        response = self.client.post(reverse("resend-code"), {"username": "anna"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_expired_code_is_rejected(self):
        self._register()
        EmailVerification.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        response = self.client.post(reverse("verify-email"), {"username": "anna", "code": self._code()})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.get(username="anna").is_active)

    def test_code_cannot_be_reused(self):
        self._register()
        payload = {"username": "anna", "code": self._code()}
        self.assertEqual(self.client.post(reverse("verify-email"), payload).status_code, 200)
        self.assertEqual(self.client.post(reverse("verify-email"), payload).status_code, 400)

    def test_resend_replaces_code_and_resets_attempts(self):
        with mock.patch("apps.users.models.secrets.randbelow", side_effect=[123456, 654321]):
            self._register()
            EmailVerification.objects.update(sent_at=timezone.now() - timedelta(minutes=2), attempts=5)
            response = self.client.post(reverse("resend-code"), {"username": "anna"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(self._code(), "654321")
        verification = EmailVerification.objects.get()
        self.assertEqual(verification.attempts, 0)
        self.assertFalse(verification.matches("123456"))
        self.assertTrue(verification.matches("654321"))

    @mock.patch("apps.users.api.send_mail", side_effect=SMTPException("unavailable"))
    def test_mail_failure_rolls_back_registration(self, _send):
        response = self._register()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(get_user_model().objects.filter(username="anna").exists())
        self.assertFalse(EmailVerification.objects.exists())

    def test_mail_failure_on_resend_preserves_previous_code(self):
        self._register()
        code = self._code()
        EmailVerification.objects.update(sent_at=timezone.now() - timedelta(minutes=2))
        with mock.patch("apps.users.api.send_mail", side_effect=SMTPException("unavailable")):
            response = self.client.post(reverse("resend-code"), {"username": "anna"})
        self.assertEqual(response.status_code, 503)
        self.assertTrue(EmailVerification.objects.get().matches(code))

    def test_mail_not_accepted_does_not_create_unverifiable_account(self):
        with mock.patch("apps.users.api.send_mail", return_value=0):
            response = self._register()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(get_user_model().objects.filter(username="anna").exists())
        self.assertFalse(EmailVerification.objects.exists())

    def test_disabled_account_without_verification_cannot_be_reactivated(self):
        get_user_model().objects.create_user("disabled", password="safe-pass-123", is_active=False)
        response = self.client.post(reverse("login"), {"username": "disabled", "password": "safe-pass-123", "data_consent": True, "consent_version": "2026-12-13"})
        self.assertEqual(response.status_code, 400)
        self.client.post(reverse("resend-code"), {"username": "disabled"})
        self.assertFalse(EmailVerification.objects.exists())

    def test_unknown_username_resend_does_not_send_email(self):
        self.assertEqual(self.client.post(reverse("resend-code"), {"username": "missing"}).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_authenticated_request_cannot_bypass_email_throttle(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        from .api import EmailThrottle
        active = get_user_model().objects.create_user("active", password="safe-pass-123")
        token = str(RefreshToken.for_user(active).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        with mock.patch.object(EmailThrottle, "THROTTLE_RATES", {"email": "1/hour"}):
            self.assertEqual(self._register().status_code, 201)
            response = self._register({**PAYLOAD, "username": "boris", "email": "boris@example.com"})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_register_rejects_duplicate_username_and_email(self):
        self._register()

        same_name = self._register({**PAYLOAD, "email": "other@example.com"})
        same_email = self._register({**PAYLOAD, "username": "boris"})

        self.assertEqual(same_name.data["username"][0], "Пользователь с таким именем уже существует.")
        self.assertEqual(same_email.data["email"][0], "Эта почта уже зарегистрирована.")


class SessionTests(APITestCase):
    def setUp(self):
        get_user_model().objects.create_user("anna", email="anna@example.com", password="safe-pass-123")

    def _login(self):
        return self.client.post(
            reverse("login"), {"username": "anna", "password": "safe-pass-123", "data_consent": True, "consent_version": "2026-12-13"}, format="json"
        ).data

    def test_login_rejects_invalid_password(self):
        response = self.client.post(
            reverse("login"), {"username": "anna", "password": "wrong-password"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_refresh_rotates_and_blacklists_old_token(self):
        session = self._login()

        rotated = self.client.post(reverse("token-refresh"), {"refresh": session["refresh"]}, format="json")
        reused = self.client.post(reverse("token-refresh"), {"refresh": session["refresh"]}, format="json")

        self.assertEqual(rotated.status_code, status.HTTP_200_OK)
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_access_token(self):
        session = self._login()

        anonymous = self.client.get(reverse("me"))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {session['access']}")
        authorized = self.client.get(reverse("me"))

        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(authorized.data["username"], "anna")


class HealthTests(APITestCase):
    def test_health_is_public(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
