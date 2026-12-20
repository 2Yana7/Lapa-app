from datetime import date
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from apps.pets.models import Pet
from apps.reminders.models import Reminder
from apps.care.models import CareEvent


class MultiPetDiaryTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("batch-owner")
        self.other = get_user_model().objects.create_user("batch-other")
        def pet(owner, name):
            return Pet.objects.create(owner=owner, name=name, species="cat", sex="female", birth_date=date(2020, 1, 1), current_weight_kg="4")
        self.first, self.second = pet(self.owner, "Буся"), pet(self.owner, "Юник")
        self.foreign = pet(self.other, "Другой")
        self.client.force_authenticate(self.owner)

    def test_shared_plan_creates_independent_series_with_same_settings(self):
        response = self.client.post("/api/reminders/batch/", {
            "pets": [self.first.pk, self.second.pk], "title": "Обработка", "event_type": "parasite_treatment",
            "due_at": "2027-01-05T09:30:00+03:00", "color": "#8064B2", "recurrence_rule": "minutes:30",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        reminders = list(Reminder.objects.order_by("id"))
        self.assertEqual(len(reminders), 2)
        self.assertNotEqual(reminders[0].series_id, reminders[1].series_id)
        self.assertEqual(reminders[0].due_at, reminders[1].due_at)
        self.assertEqual(reminders[1].color, "#8064B2")
        self.client.post(f"/api/reminders/{reminders[0].pk}/cancel/", {"scope": "future"}, format="json")
        reminders[1].refresh_from_db()
        self.assertEqual(reminders[1].status, "active")

    def test_bad_pet_rolls_back_entire_group_for_history_and_plans(self):
        for path, timestamp in [("/api/care-events/batch/", "occurred_at"), ("/api/reminders/batch/", "due_at")]:
            response = self.client.post(path, {
                "pets": [self.first.pk, self.foreign.pk], "title": "Уход", "event_type": "other",
                timestamp: "2020-01-05T09:30:00+03:00",
            }, format="json")
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Reminder.objects.exists())
        self.assertFalse(CareEvent.objects.exists())

    def test_history_group_is_saved_for_both_pets_and_rejects_duplicates(self):
        payload = {"pets": [self.first.pk, self.second.pk], "title": "Осмотр", "event_type": "vet_visit", "occurred_at": "2020-01-05T09:30:00+03:00"}
        response = self.client.post("/api/care-events/batch/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(CareEvent.objects.count(), 2)
        payload["pets"] = [self.first.pk, self.first.pk]
        self.assertEqual(self.client.post("/api/care-events/batch/", payload, format="json").status_code, 400)
        self.assertEqual(CareEvent.objects.count(), 2)
