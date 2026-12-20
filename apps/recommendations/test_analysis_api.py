from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.nutrition.models import Food, Ingredient
from apps.pets.models import ChronicCondition, Pet

from .services.safety import safety_metric

DARLING = (
    "Полнорационный корм для взрослых кошек. Состав: мясо и мясные ингредиенты, злаки, "
    "рыба и продукты ее переработки (включая лосось 4%), минеральные вещества, сахара. "
    "Гарантированные показатели: белок 6,5%, жир 2,5%, влажность 84%."
)


def ingredient(name, category=Ingredient.Category.OTHER):
    return Ingredient(raw_name=name, normalized_name=name, position=0, predicted_category=category)


class AnalysisApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user("anna", password="safe-pass-123")
        self.other = user_model.objects.create_user("boris", password="safe-pass-123")
        self.client.force_authenticate(self.user)

    def _food(self, owner=None):
        return Food.objects.create(
            owner=owner or self.user,
            name="Darling",
            target_species="cat",
            composition_text=DARLING,
            feeding_purpose="complete",
            food_form="wet",
            life_stage="adult",
        )

    def test_analysis_without_pet_lists_label_checks_and_missing_data(self):
        food = self._food()

        response = self.client.post(reverse("food-analyze", args=[food.id]), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["pet"])
        report = response.data["analysis_report"]
        codes = [metric["code"] for metric in report["metrics"]]
        self.assertEqual(codes, ["main_ration", "nutrients", "composition", "safety", "minerals"])
        missing = [item["item"] for item in report["missing"]]
        self.assertIn("кальций", missing)
        self.assertIn("список добавок", missing)
        self.assertEqual(report["tone"], "warning")

    def test_history_lists_own_analyses_only(self):
        own = self._food()
        foreign = self._food(owner=self.other)
        self.client.post(reverse("food-analyze", args=[own.id]), {}, format="json")
        self.client.force_authenticate(self.other)
        self.client.post(reverse("food-analyze", args=[foreign.id]), {}, format="json")
        self.client.force_authenticate(self.user)

        response = self.client.get(reverse("analysis-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["food"]["name"], "Darling")
        self.assertIsNone(response.data[0]["pet"])

    def test_history_detail_contains_food_and_report(self):
        food = self._food()
        created = self.client.post(reverse("food-analyze", args=[food.id]), {}, format="json").data

        response = self.client.get(reverse("analysis-detail", args=[created["id"]]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["food"]["name"], "Darling")
        self.assertIn("metrics", response.data["analysis_report"])

    def test_analysis_with_pet_keeps_personal_metrics(self):
        pet = Pet.objects.create(
            owner=self.user,
            name="Мурка",
            species="cat",
            birth_date=date(2020, 1, 1),
            sex="female",
            current_weight_kg=Decimal("4.5"),
        )
        ChronicCondition.objects.create(pet=pet, name="проблемы с суставами")
        food = self._food()
        food.dietary_profile = Food.DietaryProfile.JOINT_SUPPORT
        food.save(update_fields=["dietary_profile"])

        response = self.client.post(reverse("food-analyze", args=[food.id]), {"pet": pet.id}, format="json")

        codes = [metric["code"] for metric in response.data["analysis_report"]["metrics"]]
        self.assertEqual(codes[:3], ["main_ration", "personal", "special_support"])
        self.assertIn("safety", codes)
        metrics = {
            metric["code"]: metric
            for metric in response.data["analysis_report"]["metrics"]
        }
        self.assertFalse(
            any("сустав" in detail.lower() for detail in metrics["personal"]["details"])
        )
        self.assertTrue(
            any(
                "сустав" in detail.lower()
                for detail in metrics["special_support"]["details"]
            )
        )


class SafetyMetricTests(TestCase):
    def _food(self, text, additives=""):
        return Food(target_species="cat", composition_text=text, additives_text=additives)

    def test_propylene_glycol_is_critical_for_cats(self):
        metric = safety_metric(self._food("Состав: курица, пропиленгликоль."), [ingredient("курица")], "cat")

        self.assertEqual(metric["score"], 0)

    def test_onion_is_dangerous(self):
        metric = safety_metric(self._food("Состав: говядина, лук."), [ingredient("говядина"), ingredient("лук")], "dog")

        self.assertEqual(metric["score"], 0)

    def test_vitamin_e_is_not_bha(self):
        metric = safety_metric(
            self._food("Состав: курица.", additives="витамин Е 320 мг, таурин 1000 мг"),
            [ingredient("курица")],
            "cat",
        )

        self.assertEqual(metric["score"], 100)

    def test_cat_food_without_taurine_in_additives(self):
        metric = safety_metric(
            self._food("Состав: курица.", additives="витамин A 15000 МЕ"), [ingredient("курица")], "cat"
        )

        self.assertEqual(metric["score"], 80)
