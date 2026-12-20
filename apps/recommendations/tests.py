from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.nutrition.models import Food, Ingredient
from apps.pets.models import ChronicCondition, Pet

from .services.rules import evaluate_food


class RecommendationRuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user("rules-owner")

    def test_senior_large_breed_matches_food_profile(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Рэй",
            species=Pet.Species.DOG,
            breed="Лабрадор",
            birth_date=date(2015, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg=Decimal("30.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Senior Large",
            target_species=Food.TargetSpecies.DOG,
            composition_text="говядина, рис",
            life_stage=Food.LifeStage.SENIOR,
            target_size=Food.TargetSize.LARGE,
        )

        result = evaluate_food(pet, food)
        rules = {rule.code: rule for rule in result.rules}

        self.assertTrue(rules["life_stage"].passed)
        self.assertTrue(rules["breed_size"].passed)

    def test_cat_food_is_never_suitable_for_dog(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Рэй",
            species=Pet.Species.DOG,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg=Decimal("20.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Корм для кошек",
            target_species=Food.TargetSpecies.CAT,
            composition_text="индейка, рис, рыбий жир",
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
        )

        result = evaluate_food(pet, food)
        species_rule = next(
            rule for rule in result.rules if rule.code == "species_match"
        )

        self.assertFalse(species_rule.passed)
        self.assertEqual(result.score, 0)
        self.assertEqual(result.verdict, "unsuitable")
        self.assertEqual(result.usage_guidance["role"], "avoid")

    def test_adult_food_for_senior_dog_is_conditional(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Рэй",
            species=Pet.Species.DOG,
            breed="Лабрадор",
            birth_date=date(2015, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg=Decimal("30.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Adult Large",
            target_species=Food.TargetSpecies.DOG,
            composition_text="говядина, рис",
            life_stage=Food.LifeStage.ADULT,
            target_size=Food.TargetSize.LARGE,
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
        )

        result = evaluate_food(pet, food)
        metrics = {item["code"]: item for item in result.analysis_report["metrics"]}

        self.assertEqual(result.verdict, "conditional")
        self.assertEqual(metrics["main_ration"]["status"], "mixed")

    def test_large_breed_food_for_small_dog_is_conditional(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Лаки",
            species=Pet.Species.DOG,
            breed="Чихуахуа",
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("3.50"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Adult Large",
            target_species=Food.TargetSpecies.DOG,
            composition_text="говядина, рис",
            life_stage=Food.LifeStage.ADULT,
            target_size=Food.TargetSize.LARGE,
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
        )

        result = evaluate_food(pet, food)
        metrics = {item["code"]: item for item in result.analysis_report["metrics"]}

        self.assertEqual(result.verdict, "conditional")
        self.assertEqual(metrics["main_ration"]["status"], "mixed")

    def test_condition_profile_affects_result(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Луна",
            species=Pet.Species.CAT,
            birth_date=date(2021, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("6.00"),
        )
        ChronicCondition.objects.create(pet=pet, name="лишний вес")
        food = Food.objects.create(
            owner=self.owner,
            name="Обычный рацион",
            target_species=Food.TargetSpecies.CAT,
            composition_text="индейка, рис",
            dietary_profile=Food.DietaryProfile.STANDARD,
        )

        result = evaluate_food(pet, food)
        condition_rule = next(
            rule for rule in result.rules if rule.code == "condition_profile"
        )

        self.assertFalse(condition_rule.passed)
        self.assertEqual(condition_rule.score_delta, -20)
        metrics = {
            item["code"]: item for item in result.analysis_report["metrics"]
        }
        self.assertEqual(metrics["personal"]["score"], 100)
        self.assertEqual(metrics["special_support"]["score"], 20)

    def test_joint_diet_matches_osteochondrodysplasia(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Муся",
            species=Pet.Species.CAT,
            birth_date=date(2018, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.50"),
        )
        ChronicCondition.objects.create(pet=pet, name="остеохондродисплазия")
        food = Food.objects.create(
            owner=self.owner,
            name="Mobility",
            target_species=Food.TargetSpecies.CAT,
            composition_text=(
                "кукурузная мука, пшеничная клейковина, кукуруза, рис, "
                "белки птицы, рыбий жир, зеленогубый моллюск, "
                "глюкозамин, хондроитин, EPA/DHA"
            ),
            declared_nutrients={
                "epa_dha": {"label": "EPA/DHA", "value": 0.8, "unit": "%"},
                "glucosamine": {
                    "label": "Глюкозамин",
                    "value": 995,
                    "unit": "мг/кг",
                },
            },
            dietary_profile=Food.DietaryProfile.JOINT_SUPPORT,
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
        )
        categories = [
            Ingredient.Category.GRAIN,
            Ingredient.Category.PLANT_PROTEIN,
            Ingredient.Category.GRAIN,
            Ingredient.Category.GRAIN,
            Ingredient.Category.ANIMAL_PROTEIN,
        ]
        for position, category in enumerate(categories, start=1):
            Ingredient.objects.create(
                food=food,
                raw_name=f"ингредиент {position}",
                normalized_name=f"ингредиент {position}",
                position=position,
                predicted_category=category,
            )

        result = evaluate_food(pet, food)
        rules = {rule.code: rule for rule in result.rules}

        self.assertEqual(rules["condition_profile"].score_delta, 15)
        self.assertEqual(rules["leading_animal_protein"].score_delta, 0)
        self.assertEqual(rules["leading_animal_protein"].section, "composition")
        self.assertEqual(rules["grain_load"].score_delta, 0)
        self.assertEqual(rules["grain_load"].level, "warning")
        self.assertEqual(result.score, 100)
        self.assertEqual(result.verdict, "suitable")
        metrics = {
            item["code"]: item for item in result.analysis_report["metrics"]
        }
        self.assertEqual(len(metrics), 7)
        self.assertEqual(metrics["main_ration"]["score"], 100)
        self.assertEqual(metrics["personal"]["score"], 100)
        self.assertEqual(metrics["special_support"]["score"], 100)
        self.assertTrue(
            all(
                detail.startswith("Плюс:")
                for detail in metrics["main_ration"]["details"]
            )
        )
        self.assertTrue(metrics["personal"]["details"][0].startswith("Плюс:"))
        self.assertTrue(metrics["special_support"]["details"][0].startswith("Плюс:"))
        self.assertEqual(result.analysis_report["tone"], "neutral")

    def test_unknown_completeness_is_reported_as_missing_evidence(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Тиша",
            species=Pet.Species.CAT,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg=Decimal("5.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Без маркировки",
            target_species=Food.TargetSpecies.CAT,
            composition_text="индейка, рис",
        )

        result = evaluate_food(pet, food)

        self.assertEqual(result.usage_guidance["role"], "unknown")
        self.assertIn(
            "полнорационность продукта",
            result.usage_guidance["missing_data"],
        )

    def test_complete_food_gets_daily_portion_when_energy_is_known(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Лея",
            species=Pet.Species.CAT,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
            is_neutered=True,
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Полнорационный",
            target_species=Food.TargetSpecies.CAT,
            composition_text="индейка, рис",
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
            energy_kcal_per_100g=Decimal("100.00"),
        )

        result = evaluate_food(pet, food)

        self.assertEqual(result.usage_guidance["role"], "daily")
        self.assertEqual(result.score, 100)
        self.assertTrue(
            any(
                item["title"] == "Ориентир порции"
                for item in result.usage_guidance["items"]
            )
        )

    def test_report_separates_nutrients_and_mineral_balance(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Полный рацион",
            target_species=Food.TargetSpecies.CAT,
            composition_text="птица, рис",
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
            declared_nutrients={
                "protein": {"label": "Белок", "value": 30, "unit": "%"},
                "fat": {"label": "Жир", "value": 12, "unit": "%"},
                "calcium": {"label": "Кальций", "value": 1.2, "unit": "%"},
                "phosphorus": {
                    "label": "Фосфор",
                    "value": 0.9,
                    "unit": "%",
                },
            },
        )

        result = evaluate_food(pet, food)
        metrics = {
            item["code"]: item for item in result.analysis_report["metrics"]
        }

        self.assertEqual(metrics["nutrients"]["status"], "good")
        self.assertEqual(metrics["minerals"]["status"], "good")
        self.assertEqual(metrics["personal"]["status"], "good")

    def test_mineral_metric_names_missing_values(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Муся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
        )
        food = Food.objects.create(
            owner=self.owner,
            name="Рацион без минералов",
            target_species=Food.TargetSpecies.CAT,
            composition_text="птица, рис",
            declared_nutrients={
                "protein": {"label": "Белок", "value": 37, "unit": "%"},
                "fat": {"label": "Жир", "value": 12, "unit": "%"},
            },
        )

        result = evaluate_food(pet, food)
        mineral_metric = next(
            item
            for item in result.analysis_report["metrics"]
            if item["code"] == "minerals"
        )

        self.assertEqual(
            mineral_metric["summary"],
            "В составе не указаны кальций и фосфор — соотношение рассчитать нельзя.",
        )

    def test_renal_profile_does_not_invent_kidney_warning_without_phosphorus(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Соня",
            species=Pet.Species.CAT,
            birth_date=date(2016, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
        )
        ChronicCondition.objects.create(pet=pet, name="ХБП")
        food = Food.objects.create(
            owner=self.owner,
            name="Рацион",
            target_species=Food.TargetSpecies.CAT,
            composition_text="птица, рис",
        )

        result = evaluate_food(pet, food)
        kidney_item = next(
            item
            for item in result.usage_guidance["items"]
            if item["title"] == "Почечный профиль не подтверждён"
        )

        self.assertIn("нельзя оценить", kidney_item["text"])
        self.assertNotIn("вредит", kidney_item["text"])

    def test_standard_complete_food_keeps_basic_suitability_for_joint_profile(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Мира",
            species=Pet.Species.CAT,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
        )
        ChronicCondition.objects.create(pet=pet, name="проблемы с суставами")
        food = Food.objects.create(
            owner=self.owner,
            name="Обычный полнорационный корм",
            target_species=Food.TargetSpecies.CAT,
            composition_text="птица, злаки, масла и жиры",
            feeding_purpose=Food.FeedingPurpose.COMPLETE,
        )

        result = evaluate_food(pet, food)
        breakdown = {item["code"]: item for item in result.score_breakdown}

        self.assertEqual(result.score, 75)
        self.assertEqual(breakdown["species"]["earned"], 30)
        self.assertEqual(breakdown["feeding_purpose"]["earned"], 25)
        self.assertEqual(breakdown["health_profile"]["earned"], 0)

