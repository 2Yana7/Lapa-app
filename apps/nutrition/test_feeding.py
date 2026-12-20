from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.pets.models import Pet
from apps.reminders.models import Reminder
from .models import Food, FeedingPlan


class FeedingPlanTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("feeding-owner")
        self.other = get_user_model().objects.create_user("feeding-other")
        self.pet = Pet.objects.create(owner=self.owner, name="Буся", species="cat", sex="female", birth_date=date(2020, 1, 1), current_weight_kg="4", is_neutered=True)
        self.client.force_authenticate(self.owner)
        self.payload = {
            "pet": self.pet.pk,
            "items": [{"name": "Основной", "role": "base", "kcal_per_100g": "400", "share_percent": "100", "feeding_purpose": "complete"}],
            "feeding_times": ["20:00", "08:00"], "reminders_enabled": True,
        }

    def save(self, payload=None):
        response = self.client.put("/api/feeding-plans/current/", payload or self.payload, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def test_portions_subtract_treats_and_split_between_meals(self):
        self.payload["items"].append({"name": "Лакомство", "role": "treat", "kcal_per_100g": "100", "grams_per_day": "10", "share_percent": "0", "food_id": None, "energy_is_estimated": False})
        data = self.save().data
        calc = data["calculation"]
        expected = round((calc["energy"]["daily_kcal"] - 10) / 4, 1)
        self.assertEqual(calc["items"][0]["daily_grams"], expected)
        self.assertAlmostEqual(calc["items"][0]["meal_grams"], expected / 2, delta=0.06)
        self.assertEqual(calc["treat_kcal"], 10)
        self.assertEqual(data["feeding_times"], ["08:00", "20:00"])

    def test_mixed_foods_allocate_calories_not_equal_grams(self):
        self.payload["items"][0]["share_percent"] = "50"
        self.payload["items"].append({"name": "Влажный", "role": "base", "kcal_per_100g": "100", "share_percent": "50", "feeding_purpose": "complete"})
        items = self.save().data["calculation"]["items"]
        self.assertEqual(items[0]["daily_kcal"], items[1]["daily_kcal"])
        self.assertAlmostEqual(items[1]["daily_grams"], items[0]["daily_grams"] * 4, delta=0.3)

    def test_repeated_save_keeps_two_reminders_and_completion_carries_plan(self):
        self.save()
        ids = set(Reminder.objects.filter(status="active").values_list("pk", flat=True))
        self.save()
        self.assertEqual(set(Reminder.objects.filter(status="active").values_list("pk", flat=True)), ids)
        first = Reminder.objects.filter(status="active").first()
        changed = self.client.patch(f"/api/reminders/{first.pk}/", {"due_at": "2028-01-01T12:00:00+03:00"}, format="json")
        self.assertEqual(changed.status_code, 400)
        response = self.client.post(f"/api/reminders/{first.pk}/complete/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        following = Reminder.objects.get(series_id=first.series_id, status="active")
        self.assertEqual(following.feeding_plan_id, first.feeding_plan_id)
        self.assertEqual(Reminder.objects.filter(status="active", feeding_plan_id=first.feeding_plan_id).count(), 2)

    def test_schedule_changes_and_disabling_preserve_manual_reminders_and_history(self):
        self.save()
        plan = FeedingPlan.objects.get(pet=self.pet)
        manual = Reminder.objects.create(pet=self.pet, event_type="feeding", title="Ручная", due_at="2027-01-01T12:00:00+03:00")
        self.payload["feeding_times"] = ["09:30"]
        self.save()
        self.assertEqual(plan.reminders.filter(status="active").count(), 1)
        self.payload["reminders_enabled"] = False
        self.save()
        self.assertEqual(plan.reminders.filter(status="active").count(), 0)
        manual.refresh_from_db()
        self.assertEqual(manual.status, "active")

    def test_profile_weight_change_recalculates_saved_plan(self):
        old = self.save().data["calculation"]["energy"]["daily_kcal"]
        self.pet.current_weight_kg = Decimal("5")
        self.pet.save(update_fields=["current_weight_kg"])
        data = self.client.get(f"/api/feeding-plans/?pet={self.pet.pk}").data[0]
        self.assertGreater(data["calculation"]["energy"]["daily_kcal"], old)

    def test_foreign_pet_or_food_is_rejected(self):
        self.save()
        plan = FeedingPlan.objects.get(pet=self.pet)
        food = Food.objects.create(owner=self.other, name="Чужой", target_species="cat", composition_text="мясо")
        self.payload["items"][0]["food_id"] = food.pk
        self.assertEqual(self.client.put("/api/feeding-plans/current/", self.payload, format="json").status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/feeding-plans/{plan.pk}/").status_code, 404)
        self.assertEqual(self.client.put("/api/feeding-plans/current/", self.payload, format="json").status_code, 400)

    def test_wrong_species_treat_base_bad_shares_and_times_are_rejected(self):
        food = Food.objects.create(owner=self.owner, name="Для собак", target_species="dog", composition_text="мясо", energy_kcal_per_100g=400)
        bad_item = {**self.payload["items"][0], "food_id": food.pk}
        for changes in [
            {"items": [bad_item]},
            {"items": [{**self.payload["items"][0], "feeding_purpose": "treat"}]},
            {"items": [{**self.payload["items"][0], "feeding_purpose": "unknown"}]},
            {"items": [self.payload["items"][0], {"name": "Полнорационный как лакомство", "role": "treat", "feeding_purpose": "complete", "kcal_per_100g": "100", "grams_per_day": "5"}]},
            {"items": [{**self.payload["items"][0], "share_percent": "50"}]},
            {"items": [{**self.payload["items"][0], "kcal_per_100g": "0"}]},
            {"feeding_times": ["25:00"]}, {"feeding_times": ["08:00", "08:00"]},
        ]:
            self.assertEqual(self.client.put("/api/feeding-plans/current/", {**self.payload, **changes}, format="json").status_code, 400)
        self.assertFalse(FeedingPlan.objects.exists())
        self.assertFalse(Reminder.objects.exists())
