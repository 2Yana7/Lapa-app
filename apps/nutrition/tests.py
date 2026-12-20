from django.test import SimpleTestCase

from .services.classifier import classify_known_ingredient
from .services.ingredients import (
    extract_energy_kcal_per_100g,
    normalize_ingredient,
    parse_food_label,
    split_ingredients,
)
from .services.web_import import (
    FoodPageImportError,
    _challenge_hash,
    _is_js_cookie_challenge,
    extract_food_page,
    validate_public_url,
)


COMPLEX_LABEL = """
ИНГРЕДИЕНТЫ: кукурузная мука, пшеничная клейковина*, кукуруза, рис,
дегидратированные белки животного происхождения (птица), животные жиры,
растительная клетчатка, кукурузная клейковина,
гидролизат белков животного происхождения (вкусоароматические добавки),
рыбий жир, минеральные вещества, соевое масло, экстракт цикория,
оболочка и семена подорожника, фруктоолигосахариды,
мука из мякоти новозеландского зеленогубого моллюска (GLM 0,3 %),
гидролизат дрожжей (источник маннановых олигосахаридов), глюкозамин,
полученный путем ферментации, экстракт бархатцев прямостоячих (источник лютеина),
гидролизат из хряща (источник хондроитина).

ДОБАВКИ (в 1 кг): Питательные добавки: Витамин A: 20500 ME,
Витамин D3: 700 ME, Железо: 48 мг, Йод: 4,8 мг.

СОДЕРЖАНИЕ ПИТАТЕЛЬНЫХ ВЕЩЕСТВ: Белки: 28,0 % - Жиры: 15,0 % -
Минеральные вещества: 5,8 % - Клетчатка пищевая: 4,8 % - Фосфор: 0,6 % -
EPA/DHA: 0,8 % - Глюкозамин: 995 мг/кг - Хондроитин: 5 мг/кг.
"""

WET_LABEL = """
Состав:\
 мясо и продукты животного происхождения (включая 4% говядины), злаки,
 минеральные вещества, сахар.
Питательная (пищевая) ценность на 100г (%): сырой протеин – 6.5,
сырой жир – 4, сырая зола – 1.4, сырая клетчатка – 0.3, влага – 84.
Пищевые добавки на 1 кг: витамин В1 – 28.5 мг, витамин E – 19 мг,
таурин – 700 мг.
"""

TAB_LABEL = """Микроэлементы\tмг/кг: железо: 39; йод: 1,3; медь: 7,4.
Состав\tзлаки, белок птицы и другие белки животного происхождения,
масла и жиры, минеральные вещества, дрожжи, сахара.
"""

GUARANTEED_LABEL = """
Состав: злаки, продукты животного происхождения, жиры и масла.
Гарантируемые показатели: сырой протеин 30%, сырой жир 9%,
клетчатка сырая 3%, зола сырая 7%, кальций 1,3%, фосфор 1,0%,
таурин 1 г, Омега 3 жирные кислоты 3 г, Омега 6 жирные кислоты 30 г.
"""


class IngredientTextTests(SimpleTestCase):
    def test_split_ingredients_supports_commas_and_semicolons(self):
        result = split_ingredients("Курица 30%, рис; рыбий жир")

        self.assertEqual(result, ["курица 30%", "рис", "рыбий жир"])

    def test_normalize_ingredient_removes_percentage_and_details(self):
        result = normalize_ingredient("Курица 30% (свежая)")

        self.assertEqual(result, "Курица")

    def test_complex_label_is_split_into_sections(self):
        result = parse_food_label(COMPLEX_LABEL)

        self.assertEqual(len(result.ingredients), 20)
        self.assertIn(
            "глюкозамин, полученный путем ферментации",
            result.ingredients,
        )
        self.assertTrue(result.additives_text.startswith("Питательные добавки"))
        self.assertFalse(
            any(item.upper().startswith("ДОБАВКИ") for item in result.ingredients)
        )

    def test_complex_label_extracts_declared_nutrients(self):
        nutrients = parse_food_label(COMPLEX_LABEL).nutrients

        self.assertEqual(nutrients["protein"]["value"], 28.0)
        self.assertEqual(nutrients["epa_dha"]["value"], 0.8)
        self.assertEqual(nutrients["glucosamine"]["unit"], "мг/кг")
        self.assertEqual(nutrients["chondroitin"]["value"], 5.0)

    def test_food_label_accepts_composition_and_food_value_headings(self):
        result = parse_food_label(WET_LABEL)

        self.assertEqual(len(result.ingredients), 4)
        self.assertEqual(result.nutrients["protein"]["value"], 6.5)
        self.assertEqual(result.nutrients["moisture"]["value"], 84.0)
        self.assertIn("витамин В1", result.additives_text)

    def test_tab_separated_headings_do_not_mix_additives_with_ingredients(self):
        result = parse_food_label(TAB_LABEL)

        self.assertEqual(result.ingredients[0], "злаки")
        self.assertEqual(len(result.ingredients), 6)
        self.assertNotIn("железо", " ".join(result.ingredients))
        self.assertIn("железо", result.additives_text)

    def test_guaranteed_values_without_colons_are_extracted(self):
        result = parse_food_label(GUARANTEED_LABEL)

        self.assertEqual(len(result.ingredients), 3)
        self.assertEqual(result.nutrients["protein"]["value"], 30.0)
        self.assertEqual(result.nutrients["phosphorus"]["value"], 1.0)
        self.assertEqual(result.nutrients["taurine"]["unit"], "г")
        self.assertEqual(result.nutrients["omega_3"]["value"], 3.0)

    def test_grams_per_100g_are_percent_for_calcium_and_phosphorus(self):
        result = parse_food_label(
            "Состав: мясная мука, пшеница, рис. "
            "Содержание питательных веществ (100 г): белок - 38 г; "
            "жир - 12 г; кальций - 1,5 г; фосфор - 1,1 г. "
            "Добавленные вещества (1 кг): таурин - 1680 мг."
        )

        self.assertEqual(result.nutrients["calcium"], {
            "label": "Кальций",
            "value": 1.5,
            "unit": "%",
        })
        self.assertEqual(result.nutrients["phosphorus"], {
            "label": "Фосфор",
            "value": 1.1,
            "unit": "%",
        })
        self.assertIn("таурин", result.additives_text)

    def test_technical_additives_are_not_mixed_with_ingredients(self):
        result = parse_food_label(
            "Состав: курица, рис. Технологические добавки: "
            "загустители, натуральный краситель бета-каротин. "
            "Энергетическая ценность: 35 ккал."
        )

        self.assertEqual(result.ingredients, ["курица", "рис"])
        self.assertIn("бета-каротин", result.additives_text)
        self.assertEqual(result.nutrients["energy"]["value"], 35.0)

    def test_energy_per_kilogram_is_converted_to_100_grams(self):
        value = extract_energy_kcal_per_100g(
            "Метаболизируемая энергия: 3900 ккал/кг"
        )

        self.assertEqual(value, 390.0)

    def test_known_terms_override_statistical_classifier(self):
        expected = {
            "загустители": "additive",
            "натуральный краситель бета-каротин": "additive",
            "сахара": "carbohydrate",
            "свекловичный жом": "fiber",
            "минеральные вещества": "vitamin_mineral",
            "витамины": "vitamin_mineral",
        }

        for ingredient, category in expected.items():
            with self.subTest(ingredient=ingredient):
                classification = classify_known_ingredient(ingredient)
                self.assertIsNotNone(classification)
                self.assertEqual(classification.category, category)
                self.assertEqual(classification.confidence, 1.0)


class FoodPageImportTests(SimpleTestCase):
    def test_javascript_cookie_challenge_is_detected(self):
        html = (
            b"<script>function get_jhash(){}; "
            b"document.cookie='__js_p_'; document.cookie='__jhash_'; "
            b"window.location.href='/'</script>"
        )

        self.assertTrue(_is_js_cookie_challenge(html))
        self.assertFalse(_is_js_cookie_challenge(b"<html>Product</html>"))

    def test_javascript_cookie_challenge_hash_matches_browser_algorithm(self):
        self.assertEqual(_challenge_hash(940), 986)

    def test_product_page_populates_editable_food_draft(self):
        html = """
        <html>
          <head>
            <title>Mobility для взрослых кошек</title>
            <script type="application/ld+json">
              {
                "@type": "Product",
                "name": "Mobility Cat",
                "brand": {"name": "Example Pet"},
                "description": "Сухой полнорационный корм для взрослых кошек."
              }
            </script>
          </head>
          <body>
            <p>Дополните рацион влажным кормом в соусе.</p>
            <p>Состав: птица, рис, рыбий жир.</p>
            <p>Гарантируемые показатели: белок 30%, жир 12%.</p>
            <p>Способ употребления: сухой корм + упаковка влажного корма.</p>
          </body>
        </html>
        """

        result = extract_food_page(html, "https://example.com/food")

        self.assertEqual(result.name, "Mobility Cat")
        self.assertEqual(result.brand, "Example Pet")
        self.assertEqual(result.target_species, "cat")
        self.assertEqual(result.life_stage, "adult")
        self.assertEqual(result.food_form, "dry")
        self.assertEqual(result.feeding_purpose, "complete")
        self.assertFalse(result.is_for_neutered)
        self.assertIn("\nГарантируемые показатели:", result.composition_text)
        self.assertNotIn("Способ употребления", result.composition_text)

    def test_navigation_and_general_advice_do_not_change_product_profile(self):
        html = """
        <html>
          <head>
            <title>Влажный корм для кошек</title>
            <meta property="og:title" content="Влажный корм с уткой">
            <meta name="description" content="Влажный полнорационный корм для взрослых кошек">
          </head>
          <body>
            <nav>Для собак · Для щенков · Для мочевыделительной системы</nav>
            <h1>Влажный корм для взрослых кошек с уткой</h1>
            <p>Подходит для стерилизованных котов и кошек.</p>
            <p>100% натуральные ингредиенты: без искусственных ароматизаторов.</p>
            <h2>Содержание питательных веществ (100 г)</h2>
            <p>Белки 8 г Жиры 3 г Влага 84 г</p>
            <h2>Состав</h2>
            <p>Состав: мясо и субпродукты, утка, минеральные вещества.</p>
            <h2>Инструкции по кормлению</h2>
            <p>Влажные рационы поддерживают мочевыделительную систему.</p>
          </body>
        </html>
        """

        result = extract_food_page(html, "https://example.com/products/adult/duck")
        parsed = parse_food_label(result.composition_text)

        self.assertEqual(result.target_species, "cat")
        self.assertEqual(result.life_stage, "adult")
        self.assertEqual(result.dietary_profile, "standard")
        self.assertEqual(result.feeding_purpose, "complete")
        self.assertEqual(result.food_form, "wet")
        self.assertTrue(result.is_for_neutered)
        self.assertTrue(
            result.composition_text.lower().startswith(
                "содержание питательных веществ"
            )
        )
        self.assertEqual(parsed.nutrients["protein"]["unit"], "%")
        self.assertEqual(parsed.nutrients["moisture"]["value"], 84.0)
        self.assertNotIn("Инструкции по кормлению", result.composition_text)

    def test_product_identity_has_priority_over_dog_text_in_description(self):
        html = """
        <html>
          <head>
            <title>Hill's Prescription Diet c/d для кошек</title>
            <meta property="og:title" content="Urinary Care для кошек">
            <meta name="description" content="Интернет-магазин кормов для собак и кошек">
            <script type="application/ld+json">
              {
                "@type": "Product",
                "name": "Hill's Prescription Diet c/d для кошек",
                "description": "В каталоге также представлены товары для собак."
              }
            </script>
          </head>
          <body>
            <h1>Hill's Prescription Diet c/d для кошек</h1>
            <p>Состав: рыба, злаки, минеральные вещества.</p>
          </body>
        </html>
        """

        result = extract_food_page(
            html,
            "https://example.com/product/urinary-care-dla-kosek-ryba",
        )

        self.assertEqual(result.target_species, "cat")

    def test_transliterated_kitten_category_sets_junior_stage(self):
        html = """
        <html>
          <head><title>Лакомство для кошек с уткой</title></head>
          <body><p>Состав: утиная грудка, кукурузный крахмал.</p></body>
        </html>
        """

        result = extract_food_page(
            html,
            "https://example.com/kotyata/food/lakomstva-dlya-kotyat/duck",
        )

        self.assertEqual(result.life_stage, "junior")

    def test_soft_treat_is_not_reported_as_wet_food(self):
        html = """
        <html>
          <head>
            <title>Влажное лакомство для котят с уткой</title>
            <meta name="description" content="Мягкое лакомство для котят">
          </head>
          <body>
            <p>Состав: утиная грудка, крахмал, глицерин.</p>
            <p>Влажность 18%.</p>
          </body>
        </html>
        """

        result = extract_food_page(
            html,
            "https://example.com/kotyata/lakomstva/duck",
        )

        self.assertEqual(result.feeding_purpose, "treat")
        self.assertEqual(result.food_form, "unknown")

    def test_local_url_is_rejected(self):
        with self.assertRaises(FoodPageImportError):
            validate_public_url("http://localhost:8000/private")

