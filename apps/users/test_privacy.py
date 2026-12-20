from datetime import date, timedelta
from unittest.mock import patch
from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from apps.pets.models import Pet
from .models import AccountPrivacy
from .privacy import touch

@override_settings(LEGAL_OPERATOR_NAME="Тест", LEGAL_OPERATOR_ADDRESS="Адрес", LEGAL_CONTACT_EMAIL="test@example.com", LEGAL_DOCUMENTS_APPROVED=True, ACCOUNT_RETENTION_ENABLED=True)
class PrivacyTests(APITestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user("owner", email="owner@example.com", password="safe-pass-123")
        self.other=get_user_model().objects.create_user("other", password="safe-pass-123")
        self.client.force_authenticate(self.user)
    def record(self):
        return AccountPrivacy.objects.create(user=self.user, consent_at=timezone.now(), consent_version="2026-12-13", last_seen_at=timezone.now()-timedelta(days=740))
    def test_delete_requires_password_and_removes_only_current_account(self):
        self.assertEqual(self.client.post("/api/auth/delete-account/", {"password":"bad", "confirm":True}).status_code,400)
        pet=Pet.objects.create(owner=self.user, name="Тест", species="cat", sex="female", birth_date=date(2020,1,1), current_weight_kg=4)
        token=RefreshToken.for_user(self.user)
        self.assertEqual(self.client.post("/api/auth/delete-account/", {"password":"safe-pass-123", "confirm":True}).status_code,204)
        self.assertFalse(get_user_model().objects.filter(pk=self.user.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=self.other.pk).exists())
        self.assertFalse(Pet.objects.filter(pk=pet.pk).exists())
        from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
        self.assertFalse(OutstandingToken.objects.filter(jti=token["jti"]).exists())
    def test_unauthenticated_cannot_delete(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/auth/delete-account/", {"password":"safe-pass-123", "confirm":True}).status_code,401)
    def test_registration_rejects_missing_or_false_consent(self):
        self.client.force_authenticate(None)
        data={"username":"new", "email":"new@example.com", "password":"safe-pass-123"}
        self.assertEqual(self.client.post("/api/auth/register/",data).status_code,400)
        data.update(data_consent=False,consent_version="2026-12-13")
        self.assertEqual(self.client.post("/api/auth/register/",data).status_code,400)
    @override_settings(LEGAL_DOCUMENTS_APPROVED=False)
    def test_draft_documents_cannot_enable_registration(self):
        self.assertFalse(self.client.get("/api/privacy/").data["ready"])
    @patch("apps.users.management.commands.cleanup_inactive_accounts.send_mail", return_value=1)
    def test_dry_run_does_not_send_or_delete(self, send):
        record=self.record()
        call_command("cleanup_inactive_accounts",stdout=StringIO())
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
        send.assert_not_called()
    @patch("apps.users.management.commands.cleanup_inactive_accounts.send_mail", return_value=1)
    def test_warning_reminder_then_deletion(self, send):
        record=self.record()
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO())
        record.refresh_from_db()
        self.assertIsNotNone(record.warned_at)
        record.warned_at=timezone.now()-timedelta(days=24)
        record.save()
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO())
        record.refresh_from_db()
        self.assertIsNotNone(record.reminded_at)
        record.warned_at=timezone.now()-timedelta(days=32)
        record.reminded_at=timezone.now()-timedelta(days=8)
        record.save()
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO())
        self.assertFalse(get_user_model().objects.filter(pk=self.user.pk).exists())
    @patch("apps.users.management.commands.cleanup_inactive_accounts.send_mail", side_effect=OSError("почта недоступна"))
    def test_mail_failure_preserves_account_and_warning_clock(self, send):
        record=self.record()
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO(),stderr=StringIO())
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
    def test_activity_cancels_pending_deletion(self):
        record=self.record()
        record.warned_at=timezone.now()-timedelta(days=24)
        record.save()
        touch(self.user)
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
        self.assertGreater(record.last_seen_at,timezone.now()-timedelta(minutes=1))
    @patch("apps.users.management.commands.cleanup_inactive_accounts.send_mail", return_value=1)
    def test_accounts_without_accepted_policy_are_excluded(self, send):
        AccountPrivacy.objects.create(user=self.user,last_seen_at=timezone.now()-timedelta(days=740))
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO())
        send.assert_not_called()

    def test_recent_activity_is_read_only(self):
        record=AccountPrivacy.objects.create(user=self.user)
        with self.assertNumQueries(1):
            touch(self.user)
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
    def test_recent_activity_still_cancels_warning_immediately(self):
        record=AccountPrivacy.objects.create(user=self.user, warned_at=timezone.now(), reminded_at=timezone.now())
        touch(self.user)
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
        self.assertIsNone(record.reminded_at)
    def test_old_activity_updates_without_read_write_transaction_upgrade(self):
        record=self.record()
        touch(self.user)
        record.refresh_from_db()
        self.assertGreater(record.last_seen_at, timezone.now()-timedelta(minutes=1))
    def test_jwt_request_records_activity_and_cancels_warning(self):
        record=self.record()
        record.warned_at=timezone.now()-timedelta(days=24)
        record.save()
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+str(RefreshToken.for_user(self.user).access_token))
        self.assertEqual(self.client.get("/api/auth/me/").status_code,200)
        record.refresh_from_db()
        self.assertIsNone(record.warned_at)
    @patch("apps.users.management.commands.cleanup_inactive_accounts.send_mail", return_value=1)
    def test_missed_reminder_extends_deletion_by_seven_days(self, send):
        record=self.record()
        record.warned_at=timezone.now()-timedelta(days=40)
        record.save()
        call_command("cleanup_inactive_accounts",apply=True,stdout=StringIO())
        self.assertTrue(get_user_model().objects.filter(pk=self.user.pk).exists())
        record.refresh_from_db()
        self.assertIsNotNone(record.reminded_at)
    @override_settings(LEGAL_DOCUMENTS_APPROVED=False)
    def test_registration_is_blocked_until_documents_are_complete(self):
        self.client.force_authenticate(None)
        data={"username":"new", "email":"new@example.com", "password":"safe-pass-123", "data_consent":True,"consent_version":"2026-12-13"}
        self.assertEqual(self.client.post("/api/auth/register/",data).status_code,400)


@override_settings(DEBUG=True, LEGAL_DEMO_MODE=True, LEGAL_DOCUMENTS_APPROVED=False)
class LocalDemoTests(APITestCase):
    def test_local_demo_document_enables_only_local_requests(self):
        local=self.client.get("/api/privacy/",HTTP_HOST="localhost",REMOTE_ADDR="127.0.0.1")
        self.assertTrue(local.data["ready"])
        self.assertEqual(local.data["mode"],"demo")
        remote=self.client.get("/api/privacy/",HTTP_HOST="localhost",REMOTE_ADDR="192.0.2.1")
        self.assertFalse(remote.data["ready"])
    @override_settings(DEBUG=False)
    def test_demo_cannot_enable_production_registration(self):
        self.assertFalse(self.client.get("/api/privacy/",HTTP_HOST="localhost",REMOTE_ADDR="127.0.0.1").data["ready"])
    def test_demo_cannot_enable_retention_command(self):
        from .privacy import registration_ready
        self.assertFalse(registration_ready())
    def test_local_registration_records_demo_consent(self):
        from django.core.cache import cache
        cache.clear()
        result=self.client.post("/api/auth/register/", {"username":"demo-new", "email":"demo@example.com", "password":"Safe-demo-pass-183", "data_consent":True,"consent_version":"demo-2026-12-13"},format="json",HTTP_HOST="localhost",REMOTE_ADDR="127.0.0.1")
        self.assertEqual(result.status_code,201)
        record=AccountPrivacy.objects.get(user__username="demo-new")
        self.assertEqual(record.consent_snapshot["mode"],"demo")
