from django.test import SimpleTestCase

from apps.nutrition.models import Ingredient

from .services.composition import composition_metric


def ingredient(name, category=Ingredient.Category.OTHER):
    return Ingredient(raw_name=name, normalized_name=name, position=0, predicted_category=category)


ANIMAL = Ingredient.Category.ANIMAL_PROTEIN


class CompositionMetricTests(SimpleTestCase):
    def test_generic_economy_label_is_poor(self):
        metric = composition_metric(
            [
                ingredient("мясо и мясные ингредиенты", ANIMAL),
                ingredient("злаки", Ingredient.Category.GRAIN),
                ingredient("рыба и продукты ее переработки (включая лосось 4%)", ANIMAL),
                ingredient("минеральные вещества"),
                ingredient("сахара"),
            ]
        )

        self.assertEqual(metric["status"], "poor")
        details = " ".join(metric["details"])
        self.assertIn("«злаки»", details)
        self.assertIn("сахара", details)
        self.assertIn("«вкусового» сырья (4%)", details)

    def test_named_ingredients_with_percentages_are_good(self):
        metric = composition_metric(
            [
                ingredient("свежее мясо тунца (35%)", ANIMAL),
                ingredient("мука из дегидратированного лосося (18%)", ANIMAL),
                ingredient("горошек"),
                ingredient("гидролизат печени", ANIMAL),
            ]
        )

        self.assertEqual(metric["score"], 100)
        self.assertEqual(metric["status"], "good")

    def test_glucosamine_is_not_sugar(self):
        metric = composition_metric([ingredient("курица (30%)", ANIMAL), ingredient("глюкозамин")])

        self.assertEqual(metric["score"], 100)

    def test_unknown_without_ingredients(self):
        self.assertEqual(composition_metric([])["status"], "unknown")
