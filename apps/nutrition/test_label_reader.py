from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .services.ingredients import parse_food_label
from .services.label_reader import (
    LabelNutrient,
    LabelTranscription,
    build_draft,
    is_plausible,
)
from .services.llm_providers import (
    ClaudeProvider,
    ProviderError,
    ProviderNotConfigured,
    extract_with_fallback,
)


def make_transcription(**overrides):
    values = {
        "name": "Sterilised",
        "brand": "Бренд",
        "target_species": "cat",
        "life_stage": "adult",
        "feeding_purpose": "complete",
        "food_form": "dry",
        "dietary_profile": "urinary",
        "is_for_neutered": True,
        "ingredients_text": "Курица (25%), рис, жир животный, рыбий жир",
        "additives_text": "таурин 1500 мг/кг",
        "nutrients": [
            LabelNutrient(name="Белок", value=32, unit="%"),
            LabelNutrient(name="Жир", value=12.5, unit="%"),
            LabelNutrient(name="Фосфор", value=0.9, unit="%"),
        ],
        "energy_kcal_per_100g": 380,
        "unreadable": [],
    }
    values.update(overrides)
    return LabelTranscription(**values)


class LabelDraftTests(SimpleTestCase):
    def test_draft_text_is_understood_by_label_parser(self):
        draft = build_draft(make_transcription(), source_title="Фото")
        parsed = parse_food_label(draft["composition_text"])

        self.assertEqual(parsed.ingredients[0], "курица (25%)")
        self.assertEqual(parsed.nutrients["protein"]["value"], 32.0)
        self.assertEqual(parsed.nutrients["phosphorus"]["value"], 0.9)
        self.assertEqual(parsed.nutrients["energy"]["unit"], "ккал/100 г")
        self.assertEqual(draft["warnings"], [])

    def test_calcium_and_phosphorus_in_grams_become_percentages(self):
        draft = build_draft(
            make_transcription(
                nutrients=[
                    LabelNutrient(name="Белок", value=38, unit="%"),
                    LabelNutrient(name="Жир", value=12, unit="%"),
                    LabelNutrient(name="Кальций", value=1.5, unit="г"),
                    LabelNutrient(name="Фосфор", value=1.1, unit="г"),
                ],
            ),
            source_title="Карточка товара",
        )
        parsed = parse_food_label(draft["composition_text"])

        self.assertEqual(parsed.nutrients["calcium"]["unit"], "%")
        self.assertEqual(parsed.nutrients["calcium"]["value"], 1.5)
        self.assertEqual(parsed.nutrients["phosphorus"]["unit"], "%")
        self.assertEqual(parsed.nutrients["phosphorus"]["value"], 1.1)

    def test_unknown_values_fall_back_to_defaults_with_warning(self):
        draft = build_draft(
            make_transcription(target_species="hamster", dietary_profile="magic"),
            source_title="Фото",
        )

        self.assertEqual(draft["target_species"], "cat")
        self.assertEqual(draft["dietary_profile"], "standard")
        self.assertIn("Не удалось определить вид животного — проверьте поле.", draft["warnings"])

    def test_implausible_numbers_are_rejected(self):
        self.assertFalse(is_plausible(make_transcription(ingredients_text="")))
        self.assertFalse(
            is_plausible(
                make_transcription(
                    nutrients=[
                        LabelNutrient(name="Белок", value=80, unit="%"),
                        LabelNutrient(name="Жир", value=40, unit="%"),
                    ]
                )
            )
        )
        self.assertFalse(is_plausible(make_transcription(energy_kcal_per_100g=3800)))


class FallbackTests(SimpleTestCase):
    def test_fallback_model_is_used_when_primary_fails_check(self):
        provider = mock.Mock()
        provider.extract.side_effect = [
            make_transcription(ingredients_text=""),
            make_transcription(),
        ]

        result, model = extract_with_fallback(
            provider,
            models=("cheap", "strong"),
            system="",
            prompt="",
            images=[],
            schema=LabelTranscription,
            is_acceptable=is_plausible,
        )

        self.assertEqual(model, "strong")
        self.assertEqual(result.name, "Sterilised")

    def test_error_when_all_models_fail(self):
        provider = mock.Mock()
        provider.extract.side_effect = ProviderError("boom")

        with self.assertRaises(ProviderError):
            extract_with_fallback(
                provider,
                models=("cheap", ""),
                system="",
                prompt="",
                images=[],
                schema=LabelTranscription,
                is_acceptable=is_plausible,
            )


class ClaudeProviderConfigTests(SimpleTestCase):
    @mock.patch.dict("os.environ", {"LLM_CLAUDE_BASE_URL": "https://gateway.example"}, clear=True)
    def test_gateway_requires_token(self):
        with self.assertRaises(ProviderNotConfigured):
            ClaudeProvider()

    @mock.patch.dict(
        "os.environ",
        {
            "LLM_CLAUDE_BASE_URL": "https://gateway.example",
            "LLM_CLAUDE_AUTH_TOKEN": "token",
            # чужой адрес из окружения инструментов не должен перебить шлюз
            "ANTHROPIC_BASE_URL": "https://other.example",
        },
        clear=True,
    )
    def test_gateway_url_wins_over_inherited_anthropic_base_url(self):
        provider = ClaudeProvider()

        self.assertEqual(str(provider._client.base_url).rstrip("/"), "https://gateway.example")

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_requires_some_credentials(self):
        with self.assertRaises(ProviderNotConfigured):
            ClaudeProvider()


class ReadLabelApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        user = get_user_model().objects.create_user("anna", password="safe-pass-123")
        self.client.force_authenticate(user)
        self.url = reverse("food-read-label")

    def _photo(self, content_type="image/jpeg"):
        return SimpleUploadedFile("label.jpg", b"fake-image", content_type=content_type)

    @mock.patch("apps.nutrition.api.read_label")
    def test_returns_editable_draft(self, read_label):
        read_label.return_value = build_draft(make_transcription(), source_title="Фото")

        response = self.client.post(self.url, {"images": [self._photo()]}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Sterilised")
        image = read_label.call_args.args[0][0]
        self.assertEqual(image.media_type, "image/jpeg")

    def test_rejects_request_without_photos(self):
        response = self.client.post(self.url, {}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rejects_unsupported_file_type(self):
        response = self.client.post(
            self.url, {"images": [self._photo("application/pdf")]}, format="multipart"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_device_text_requires_authentication(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(reverse("food-read-label-text"), {"text": "label"}).status_code, 401)

    def test_incomplete_device_text_requests_photo(self):
        response = self.client.post(reverse("food-read-label-text"), {"text": "COCTAB"})
        self.assertEqual(response.status_code, 422)
        self.assertTrue(response.data["fallback"])

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    def test_english_device_text_needs_no_llm(self, transcribe):
        text = ("Complete dry food for adult cats.\nComposition: chicken (30%), rice, maize, fish oil.\n"
                "Analytical constituents: crude protein 32%, fat content 14%, crude ash 7%, crude fibre 3%, moisture 8%.\n"
                "Metabolisable energy: 3900 kcal/kg.")
        response = self.client.post(reverse("food-read-label-text"), {"text": text})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["feeding_purpose"], "complete")
        self.assertEqual(response.data["energy_kcal_per_100g"], 390)
        self.assertEqual(response.data["target_species"], "cat")
        parsed = parse_food_label(response.data["composition_text"])
        self.assertEqual(parsed.nutrients["protein"]["value"], 32)
        self.assertEqual(len([k for k in parsed.nutrients if k != "energy"]), 5)
        transcribe.assert_not_called()

    @mock.patch("apps.nutrition.api.read_label", side_effect=ProviderNotConfigured("no key"))
    def test_reports_missing_configuration(self, _read_label):
        response = self.client.post(self.url, {"images": [self._photo()]}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    @mock.patch("apps.nutrition.api.read_label", side_effect=ProviderError("bad"))
    def test_reports_provider_failure(self, _read_label):
        response = self.client.post(self.url, {"images": [self._photo()]}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)


class ReadLabelPipelineTests(TestCase):
    OCR_TEXT = (
        "Полнорационный корм для кошек. Состав: курица (30%), рис, кукуруза, рыбий жир. "
        "Пищевые добавки: таурин 1500 мг. Гарантированные показатели: белок 32%, жир 14%, "
        "зола 7%, клетчатка 3%, влажность 8%."
    )

    def _image(self, data=b"photo-bytes"):
        from .services.llm_providers import LabelImage

        return LabelImage(data=data, media_type="image/jpeg")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    @mock.patch("apps.nutrition.services.label_reader.recognize")
    def test_confident_ocr_skips_llm_and_is_cached(self, recognize, transcribe):
        from .services.label_reader import read_label
        from .services.ocr import OcrResult

        recognize.return_value = OcrResult(text=self.OCR_TEXT, confidence=92)

        first = read_label([self._image()])
        second = read_label([self._image()])

        transcribe.assert_not_called()
        self.assertEqual(recognize.call_count, 1)
        self.assertEqual(first, second)
        self.assertIn("без нейросети", first["source_title"])
        self.assertEqual(first["feeding_purpose"], "complete")
        self.assertIn("курица (30%)", first["composition_text"])

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    @mock.patch("apps.nutrition.services.label_reader.recognize")
    def test_low_confidence_ocr_falls_back_to_llm(self, recognize, transcribe):
        from .services.label_reader import read_label
        from .services.ocr import OcrResult

        recognize.return_value = OcrResult(text=self.OCR_TEXT, confidence=40)
        transcribe.return_value = (make_transcription(), "claude: claude-haiku-5-5")

        draft = read_label([self._image(b"other-photo")])

        transcribe.assert_called_once()
        self.assertEqual(draft["name"], "Sterilised")

    @mock.patch("apps.nutrition.services.label_reader._transcribe")
    @mock.patch("apps.nutrition.services.label_reader.recognize", return_value=None)
    def test_unavailable_ocr_falls_back_and_caches_haiku(self, recognize, transcribe):
        from .services.label_reader import read_label
        transcribe.return_value = (make_transcription(), "claude: claude-haiku-5-5")
        result = read_label([self._image()])
        self.assertIn("haiku", result["source_title"])
        self.assertEqual(read_label([self._image()]), result)
        transcribe.assert_called_once()
        recognize.assert_called_once()
