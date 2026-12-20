from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .services.energy_estimate import estimate_energy_kcal_per_100g
from .services.label_reader import LabelNutrient, LabelTranscription, read_product_page
from .services.llm_providers import ProviderError
from .services.web_import import ImportedFoodPage


def percent(value):
    return {"value": value, "unit": "%"}


def make_page(page_text="Состав: тунец (35%), лосось. Аналитический состав: белок 33%."):
    return ImportedFoodPage(
        source_url="https://shop.example/food",
        source_title="Корм — Магазин",
        name="Корм для кошек",
        brand="Магазин",
        composition_text="",
        target_species="cat",
        life_stage="adult",
        dietary_profile="standard",
        feeding_purpose="unknown",
        food_form="dry",
        is_for_neutered=False,
        energy_kcal_per_100g=None,
        warnings=[
            "Карточка товара найдена, но состав и показатели не удалось распознать. "
            "Вставьте данные с упаковки вручную."
        ],
        page_text=page_text,
    )


def make_transcription(**overrides):
    values = {
        "name": "Primordial Cat Adult",
        "brand": "Primordial",
        "target_species": "cat",
        "life_stage": "adult",
        "feeding_purpose": "complete",
        "food_form": "dry",
        "dietary_profile": "standard",
        "is_for_neutered": False,
        "ingredients_text": "тунец (35%), лосось",
        "additives_text": None,
        "nutrients": [LabelNutrient(name="Сырой белок", value=33, unit="%")],
        "energy_kcal_per_100g": None,
        "unreadable": [],
    }
    values.update(overrides)
    return LabelTranscription(**values)


class EnergyEstimateTests(SimpleTestCase):
    def test_modified_atwater_from_guaranteed_analysis(self):
        nutrients = {
            "protein": percent(33),
            "fat": percent(16),
            "fiber": percent(2.6),
            "ash": percent(7.9),
            "moisture": percent(8),
        }

        # 3,5·33 + 8,5·16 + 3,5·(100 − 33 − 16 − 2,6 − 7,9 − 8) = 365,25
        self.assertAlmostEqual(estimate_energy_kcal_per_100g(nutrients), 365.2, delta=0.1)

    def test_no_estimate_without_full_analysis(self):
        self.assertIsNone(estimate_energy_kcal_per_100g({"protein": percent(33), "fat": percent(16)}))


class ReadProductPageTests(TestCase):
    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_complete_feed_is_dropped_when_page_does_not_say_so(self, transcribe):
        transcribe.return_value = (make_transcription(), "claude: test")

        draft = read_product_page(make_page())

        self.assertEqual(draft["feeding_purpose"], "unknown")
        self.assertEqual(draft["brand"], "Primordial")
        self.assertEqual(draft["source_url"], "https://shop.example/food")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_complete_feed_is_kept_when_page_says_so(self, transcribe):
        transcribe.return_value = (make_transcription(), "claude: test")

        draft = read_product_page(make_page("Полнорационный корм. Состав: тунец (35%), лосось."))

        self.assertEqual(draft["feeding_purpose"], "complete")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_product_species_from_parser_overrides_llm_navigation_noise(self, transcribe):
        transcribe.return_value = (
            make_transcription(target_species="dog"),
            "claude: test",
        )

        draft = read_product_page(make_page())

        self.assertEqual(draft["target_species"], "cat")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_marketing_claim_does_not_create_specialized_profile(self, transcribe):
        transcribe.return_value = (
            make_transcription(dietary_profile="urinary"),
            "claude: test",
        )
        page = make_page(
            "Поддерживает здоровье мочевыделительной системы. "
            "Состав: тунец (35%), лосось."
        )

        draft = read_product_page(page)

        self.assertEqual(draft["dietary_profile"], "standard")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_page_age_and_form_override_missing_model_values(self, transcribe):
        transcribe.return_value = (
            make_transcription(life_stage="all", food_form=None),
            "claude: test",
        )
        page = make_page()
        page = ImportedFoodPage(
            **{
                **page.__dict__,
                "life_stage": "junior",
                "food_form": "wet",
            }
        )

        draft = read_product_page(page)

        self.assertEqual(draft["life_stage"], "junior")
        self.assertEqual(draft["food_form"], "wet")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_treat_does_not_keep_wet_food_form(self, transcribe):
        transcribe.return_value = (
            make_transcription(feeding_purpose="treat", food_form="wet"),
            "claude: test",
        )
        page = make_page("Лакомство. Состав: тунец (35%), лосось.")

        draft = read_product_page(page)

        self.assertEqual(draft["feeding_purpose"], "treat")
        self.assertEqual(draft["food_form"], "unknown")


class ImportUrlApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        user = get_user_model().objects.create_user("anna", password="safe-pass-123")
        self.client.force_authenticate(user)
        self.url = reverse("food-import-url")

    @mock.patch("apps.nutrition.api.read_product_page")
    @mock.patch("apps.nutrition.api.import_food_page")
    def test_uses_llm_draft(self, import_page, read_page):
        import_page.return_value = make_page()
        read_page.return_value = {"name": "Primordial Cat Adult", "warnings": []}

        response = self.client.post(self.url, {"url": "https://shop.example/food"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Primordial Cat Adult")

    @mock.patch("apps.nutrition.api.read_product_page", side_effect=ProviderError("down"))
    @mock.patch("apps.nutrition.api.import_food_page")
    def test_falls_back_to_parser_when_llm_fails(self, import_page, _read_page):
        import_page.return_value = make_page()

        response = self.client.post(self.url, {"url": "https://shop.example/food"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["brand"], "Магазин")
        self.assertNotIn("page_text", response.data)
