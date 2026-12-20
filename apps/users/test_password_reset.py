from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from apps.pets.models import Pet
from .models import PasswordResetCode, EmailVerification


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user("reset-user", email="reset@example.com", password="Old-Good-Pass-184")
        self.pet = Pet.objects.create(owner=self.user, name="Буся", species="cat", sex="female", birth_date=date(2020, 1, 1), current_weight_kg="4")

    def request_code(self):
        result = self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("code", result.data)
        return mail.outbox[-1].body.split("Код восстановления пароля: ")[1].splitlines()[0]

    def confirm(self, code, **changes):
        return self.client.post("/api/auth/password-reset/confirm/", {
            "email": self.user.email, "code": code, "password": "New-Strong-Pass-847!", **changes,
        })

    def test_six_digit_code_is_one_time_and_preserves_pet(self):
        with patch("apps.users.models.secrets.randbelow", return_value=1234):
            code = self.request_code()
        self.assertEqual(code, "001234")
        self.assertNotEqual(PasswordResetCode.objects.get().code_hash, code)
        self.assertEqual(self.confirm(code).status_code, 200)
        self.user.refresh_from_db()
        self.pet.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Strong-Pass-847!"))
        self.assertEqual(self.pet.owner_id, self.user.pk)
        self.assertFalse(PasswordResetCode.objects.exists())
        self.assertEqual(self.confirm(code).status_code, 400)

    def test_bad_code_or_weak_password_does_not_change_password(self):
        code = self.request_code()
        self.assertEqual(self.confirm("bad-code").status_code, 400)
        self.assertEqual(self.confirm(code, password="123").status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Good-Pass-184"))

    def test_expired_code_is_rejected(self):
        code = self.request_code()
        PasswordResetCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.confirm(code).status_code, 400)

    def test_five_wrong_attempts_persist_and_block_even_correct_code(self):
        code = self.request_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.confirm(wrong).status_code, 400)
        self.assertEqual(PasswordResetCode.objects.get().attempts, 5)
        self.assertEqual(self.confirm(code).status_code, 400)

    def test_repeat_request_inside_minute_does_not_replace_code(self):
        code = self.request_code()
        response = self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.confirm(code).status_code, 200)

    def test_resend_invalidates_previous_code(self):
        with patch("apps.users.models.secrets.randbelow", return_value=123456):
            old = self.request_code()
        PasswordResetCode.objects.update(sent_at=timezone.now() - timedelta(minutes=2))
        with patch("apps.users.models.secrets.randbelow", return_value=234567):
            new = self.request_code()
        self.assertEqual(self.confirm(old).status_code, 400)
        self.assertEqual(self.confirm(new).status_code, 200)

    def test_smtp_failure_does_not_keep_new_code(self):
        with patch("apps.users.api.send_mail", return_value=0):
            response = self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(response.status_code, 503)
        self.assertFalse(PasswordResetCode.objects.exists())

    def test_failed_resend_preserves_previous_code(self):
        code = self.request_code()
        PasswordResetCode.objects.update(sent_at=timezone.now() - timedelta(minutes=2))
        with patch("apps.users.api.send_mail", return_value=0):
            response = self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.confirm(code).status_code, 200)

    def test_unknown_email_response_is_identical(self):
        first = self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        second = self.client.post("/api/auth/password-reset/", {"email": "unknown@example.com"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data, second.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_other_email_cannot_use_code(self):
        code = self.request_code()
        self.assertEqual(self.confirm(code, email="unknown@example.com").status_code, 400)
        self.assertEqual(self.confirm(code).status_code, 200)

    def test_external_password_change_invalidates_code(self):
        code = self.request_code()
        self.user.set_password("Changed-Elsewhere-593!")
        self.user.save()
        self.assertEqual(self.confirm(code).status_code, 400)

    def test_reset_revokes_existing_refresh_session(self):
        old = str(RefreshToken.for_user(self.user))
        code = self.request_code()
        self.assertEqual(self.confirm(code).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": old}).status_code, 401)

    def test_login_accepts_email_case_insensitively_and_username(self):
        for identifier in [self.user.username, "RESET@EXAMPLE.COM"]:
            response = self.client.post("/api/auth/login/", {"username": identifier, "password": "Old-Good-Pass-184"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("access", response.data)

    def test_email_login_preserves_verification_requirement(self):
        self.user.is_active = False
        self.user.save()
        EmailVerification.issue(self.user)
        response = self.client.post("/api/auth/login/", {"username": self.user.email, "password": "Old-Good-Pass-184"})
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.data["verification_required"])

    def test_inactive_account_cannot_reset_password(self):
        self.user.is_active = False
        self.user.save()
        self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PasswordResetCode.objects.exists())

    def test_duplicate_email_does_not_reset_arbitrary_account(self):
        get_user_model().objects.create_user("other-user", email=self.user.email.upper(), password="Other-Good-Pass-184")
        self.client.post("/api/auth/password-reset/", {"email": self.user.email})
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PasswordResetCode.objects.exists())
