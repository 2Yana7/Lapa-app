from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.care.models import CareEvent
from apps.pets.models import Pet
from .models import Reminder


class DiaryCompletionTests(APITestCase):
    def test_hourly_reminder_keeps_the_time_and_can_be_cancelled(self):
        owner = get_user_model().objects.create_user(username="hourly-owner")
        pet = Pet.objects.create(
            owner=owner, name="Буся", species="cat", sex="female",
            birth_date=date(2021, 1, 1), current_weight_kg="4.0",
        )
        self.client.force_authenticate(owner)
        due = timezone.now() - timedelta(hours=4)
        payload = {
            "pet": pet.pk, "title": "Уход", "due_at": due.isoformat(), "recurrence_rule": "hours:2",
        }
        invalid = self.client.post("/api/reminders/", {**payload, "recurrence_rule": "hours:0"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        created = self.client.post("/api/reminders/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        path = f"/api/reminders/{created.data['id']}/complete/"
        self.assertEqual(self.client.post(path, {"occurred_at": (due + timedelta(minutes=10)).isoformat()}, format="json").status_code, 200)
        next_reminder = Reminder.objects.get(pet=pet, status=Reminder.Status.ACTIVE)
        self.assertEqual(next_reminder.due_at, due + timedelta(hours=2))
        other = get_user_model().objects.create_user(username="other-hourly-owner")
        cancel_path = f"/api/reminders/{next_reminder.pk}/cancel/"
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(cancel_path, {}, format="json").status_code, 404)
        self.client.force_authenticate(owner)
        self.assertEqual(self.client.post(cancel_path, {}, format="json").status_code, 200)
        self.assertFalse(Reminder.objects.filter(pet=pet, status=Reminder.Status.ACTIVE).exists())
        self.assertEqual(CareEvent.objects.filter(pet=pet).count(), 1)

    def test_monthly_series_starts_from_history_and_preserves_the_original_day(self):
        owner = get_user_model().objects.create_user(username="repeat-owner")
        pet = Pet.objects.create(
            owner=owner, name="Буся", species="cat", sex="female",
            birth_date=date(2019, 1, 1), current_weight_kg="4.0",
        )
        self.client.force_authenticate(owner)
        event = self.client.post("/api/care-events/", {
            "pet": pet.pk, "event_type": "other", "title": "Контрольная запись",
            "occurred_at": "2020-01-31T12:00:00+03:00", "recurrence_rule": "monthly",
        }, format="json")
        self.assertEqual(event.status_code, 201)
        february = Reminder.objects.get(pet=pet, status=Reminder.Status.ACTIVE)
        self.assertEqual(timezone.localdate(february.due_at), date(2020, 2, 29))

        path = f"/api/reminders/{february.pk}/complete/"
        payload = {"occurred_at": "2020-02-29T11:00:00+03:00"}
        self.assertEqual(self.client.post(path, payload, format="json").status_code, 200)
        self.assertEqual(self.client.post(path, payload, format="json").status_code, 200)
        march = Reminder.objects.get(pet=pet, status=Reminder.Status.ACTIVE)
        self.assertEqual(timezone.localdate(march.due_at), date(2020, 3, 31))
        self.assertEqual(CareEvent.objects.filter(pet=pet).count(), 2)

        changed = self.client.patch(f"/api/reminders/{march.pk}/", {"recurrence_rule": ""}, format="json")
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(self.client.post(f"/api/reminders/{march.pk}/complete/", {}, format="json").status_code, 200)
        self.assertFalse(Reminder.objects.filter(pet=pet, status=Reminder.Status.ACTIVE).exists())

    def test_rabies_plan_reschedules_one_auto_reminder_and_keeps_validity_separate(self):
        owner = get_user_model().objects.create_user(username="vaccine-owner")
        pet = Pet.objects.create(
            owner=owner, name="Буся", species="cat", sex="female",
            birth_date=date(2021, 1, 1), current_weight_kg="4.0",
        )
        self.client.force_authenticate(owner)
        created = self.client.post("/api/reminders/", {
            "pet": pet.pk, "event_type": "vaccination", "title": "Прививка от бешенства",
            "due_at": "2027-05-17T12:00:00+03:00", "valid_until": "2027-05-17",
            "is_rabies": True, "preparation_days": 14,
        }, format="json")
        self.assertEqual(created.status_code, 201)
        parent_id = created.data["id"]
        child = Reminder.objects.get(preparation_for_id=parent_id)
        self.assertEqual(timezone.localtime(child.due_at).date(), date(2027, 5, 3))
        url = f"/api/reminders/{parent_id}/"
        moved = self.client.patch(url, {"due_at": "2027-05-18T12:00:00+03:00"}, format="json")
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.data["valid_until"], "2027-05-17")
        child.refresh_from_db()
        self.assertEqual(timezone.localtime(child.due_at).date(), date(2027, 5, 4))
        self.assertEqual(Reminder.objects.filter(preparation_for_id=parent_id).count(), 1)

        completed = self.client.post(f"/api/reminders/{child.pk}/complete/", {}, format="json")
        self.assertEqual(completed.status_code, 200)
        self.assertTrue(completed.data["event"]["metadata"]["automatic"])
        self.assertEqual(self.client.patch(url, {"preparation_days": None}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"preparation_days": 14}, format="json").status_code, 200)
        child.refresh_from_db()
        self.assertEqual(child.status, Reminder.Status.COMPLETED)
        self.assertEqual(Reminder.objects.filter(preparation_for_id=parent_id, status="active").count(), 0)

    def test_completion_moves_reminder_to_history_once_with_actual_date(self):
        owner = get_user_model().objects.create_user(username="diary-owner")
        other = get_user_model().objects.create_user(username="other-diary-owner")
        pet = Pet.objects.create(
            owner=owner, name="Буся", species="cat", sex="female",
            birth_date=date(2021, 1, 1), current_weight_kg="4.0",
        )
        self.client.force_authenticate(owner)
        now = timezone.now()
        created = self.client.post("/api/reminders/", {
            "pet": pet.pk, "event_type": "vaccination", "title": "Прививка",
            "description": "Запись из ежедневника", "due_at": (now - timedelta(days=3)).isoformat(),
        }, format="json")
        self.assertEqual(created.status_code, 201)
        url = f"/api/reminders/{created.data['id']}/complete/"

        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 404)
        self.client.force_authenticate(owner)
        future = self.client.post(url, {"occurred_at": (now + timedelta(days=1)).isoformat()}, format="json")
        self.assertEqual(future.status_code, 400)

        actual = now - timedelta(days=1)
        payload = {"occurred_at": actual.isoformat()}
        completed = self.client.post(url, payload, format="json")
        self.assertEqual(completed.status_code, 200)
        again = self.client.post(url, payload, format="json")
        self.assertEqual(again.data["event"]["id"], completed.data["event"]["id"])
        self.assertEqual(self.client.get("/api/reminders/?status=active").data, [])
        event = CareEvent.objects.get(pet=pet)
        self.assertEqual(event.occurred_at, actual)
        self.assertEqual(event.event_type, "vaccination")
        self.assertEqual(event.description, "Запись из ежедневника")
        self.assertEqual(self.client.get("/api/care-events/").data[0]["id"], event.pk)


class DiarySeriesTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="series-owner")
        self.pet = Pet.objects.create(
            owner=self.owner, name="Буся", species="cat", sex="female",
            birth_date=date(2021, 1, 1), current_weight_kg="4.0",
        )
        self.client.force_authenticate(self.owner)
        self.due = timezone.now().replace(second=0, microsecond=0) - timedelta(days=1)

    def create_plan(self, **fields):
        response = self.client.post("/api/reminders/", {
            "pet": self.pet.pk, "title": "Одинаковое название", "due_at": self.due.isoformat(),
            "recurrence_rule": "minutes:1595", "color": "#8064B2", **fields,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return Reminder.objects.get(pk=response.data["id"])

    def test_delete_one_occurrence_continues_exact_interval_once_and_preserves_color(self):
        first = self.create_plan()
        url = f"/api/reminders/{first.pk}/cancel/"
        for _ in range(2):
            response = self.client.post(url, {"scope": "occurrence"}, format="json")
            self.assertEqual(response.status_code, 200)
        following = Reminder.objects.get(pet=self.pet, status="active")
        self.assertEqual(following.due_at, first.due_at + timedelta(minutes=1595))
        self.assertEqual(following.series_id, first.series_id)
        self.assertEqual(following.color, "#8064B2")
        self.assertFalse(CareEvent.objects.filter(pet=self.pet).exists())

    def test_stop_series_leaves_prior_history_and_unrelated_same_title(self):
        first = self.create_plan(event_type="vaccination", is_rabies=True, preparation_days=14)
        unrelated = self.create_plan()
        response = self.client.post(f"/api/reminders/{first.pk}/complete/", {"occurred_at": self.due.isoformat()}, format="json")
        self.assertEqual(response.status_code, 200)
        event = CareEvent.objects.get(pk=response.data["event"]["id"])
        self.assertEqual(event.series_id, first.series_id)
        self.assertEqual(event.color, first.color)
        following = Reminder.objects.get(series_id=first.series_id, status="active")
        child = Reminder.objects.get(preparation_for=following)
        stopped = self.client.post(f"/api/reminders/{following.pk}/cancel/", {"scope": "future"}, format="json")
        self.assertEqual(stopped.status_code, 200)
        child.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertEqual(child.status, "cancelled")
        self.assertEqual(unrelated.status, "active")
        self.assertTrue(CareEvent.objects.filter(pk=event.pk).exists())

    def test_history_deletion_can_retain_or_stop_future_and_is_owner_scoped(self):
        first = self.create_plan()
        response = self.client.post(f"/api/reminders/{first.pk}/complete/", {"occurred_at": self.due.isoformat()}, format="json")
        event_id = response.data["event"]["id"]
        url = f"/api/care-events/{event_id}/remove/"
        stranger = get_user_model().objects.create_user(username="series-stranger")
        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.post(url, {"scope": "future"}, format="json").status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(url, {"scope": "occurrence"}, format="json").status_code, 200)
        following = Reminder.objects.get(series_id=first.series_id, status="active")
        done = self.client.post(f"/api/reminders/{following.pk}/complete/", {"occurred_at": self.due.isoformat()}, format="json")
        self.assertEqual(done.status_code, 200)
        event_id = done.data["event"]["id"]
        removed = self.client.post(f"/api/care-events/{event_id}/remove/", {"scope": "future"}, format="json")
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(Reminder.objects.filter(series_id=first.series_id, status="active").exists())

    def test_invalid_scope_color_and_unbounded_intervals_do_not_mutate_data(self):
        first = self.create_plan()
        self.assertEqual(self.client.post(f"/api/reminders/{first.pk}/cancel/", {"scope": "all"}, format="json").status_code, 400)
        for changes in ({"color": "red"}, {"recurrence_rule": "minutes:52560001"}, {"recurrence_rule": "years:101"}):
            self.assertEqual(self.client.patch(f"/api/reminders/{first.pk}/", changes, format="json").status_code, 400)
        first.refresh_from_db()
        self.assertEqual(first.status, "active")
        self.assertEqual(first.color, "#8064B2")

    def test_history_series_and_time_survive_edits(self):
        response = self.client.post("/api/care-events/", {
            "pet": self.pet.pk, "event_type": "other", "title": "Контроль",
            "occurred_at": self.due.isoformat(), "recurrence_rule": "years:1", "color": "#4483AE",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        event = CareEvent.objects.get(pk=response.data["id"])
        following = Reminder.objects.get(series_id=event.series_id)
        self.assertEqual(following.color, "#4483AE")
        self.assertEqual(timezone.localtime(following.due_at).time(), timezone.localtime(event.occurred_at).time())
        changed = self.client.patch(f"/api/care-events/{event.pk}/", {"title": "Уточнение", "color": ""}, format="json")
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.data["series_id"], response.data["series_id"])
