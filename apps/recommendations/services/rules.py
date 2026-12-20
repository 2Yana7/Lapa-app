from dataclasses import asdict, dataclass
from datetime import date

from apps.nutrition.models import Food, Ingredient
from apps.pets.models import Pet
from apps.pets.services.breeds import get_breed_profile
from apps.pets.services.energy import estimate_daily_energy

from .composition import composition_metric
from .safety import safety_metric


@dataclass(frozen=True)
class RuleResult:
    code: str
    passed: bool
    score_delta: int
    message: str
    section: str = "compatibility"
    level: str = ""

    def as_dict(self):
        data = asdict(self)
        if not data["level"]:
            data["level"] = "positive" if self.passed else _level_from_delta(self.score_delta)
        return data


@dataclass(frozen=True)
class RecommendationResult:
    score: int
    verdict: str
    explanation: str
    rules: list[RuleResult]
    usage_guidance: dict
    score_breakdown: list[dict]
    analysis_report: dict


def evaluate_food(pet: Pet, food: Food) -> RecommendationResult:
    ingredients = list(food.ingredients.all())
    rules = [
        _species_rule(pet, food),
        _allergy_rule(pet, ingredients),
        _life_stage_rule(pet, food),
        _feeding_purpose_rule(food),
        _breed_size_rule(pet, food),
        _condition_rule(pet, food),
        _neutered_rule(pet, food),
        _protein_rule(ingredients),
        _grain_load_rule(ingredients),
    ]
    score, score_breakdown = _calculate_compatibility_score(pet, food, rules)

    has_critical_mismatch = any(
        not rule.passed and rule.code in {"species_match", "allergy_check"}
        for rule in rules
    )
    has_basic_limitation = any(
        not rule.passed
        and rule.code in {"life_stage", "feeding_purpose", "breed_size"}
        for rule in rules
    )

    if has_critical_mismatch:
        verdict = "unsuitable"
    elif has_basic_limitation:
        verdict = "conditional"
    elif score >= 75:
        verdict = "suitable"
    elif score >= 50:
        verdict = "conditional"
    else:
        verdict = "unsuitable"

    explanation = " ".join(rule.message for rule in rules)
    usage_guidance = _build_usage_guidance(pet, food, rules)
    analysis_report = _build_analysis_report(pet, food, rules, ingredients)
    return RecommendationResult(
        score,
        verdict,
        explanation,
        rules,
        usage_guidance,
        score_breakdown,
        analysis_report,
    )


def _species_rule(pet: Pet, food: Food) -> RuleResult:
    passed = pet.species == food.target_species
    return RuleResult(
        code="species_match",
        passed=passed,
        score_delta=0 if passed else -70,
        message=(
            "Корм предназначен для этого вида животного."
            if passed
            else "Корм предназначен для другого вида животного."
        ),
    )


def _allergy_rule(pet: Pet, ingredients: list[Ingredient]) -> RuleResult:
    allergy_names = [item.name.lower() for item in pet.allergies.all()]
    ingredient_text = " ".join(item.raw_name.lower() for item in ingredients)
    matches = [
        name
        for name in allergy_names
        if any(alias in ingredient_text for alias in _allergen_aliases(name))
    ]
    passed = not matches

    return RuleResult(
        code="allergy_check",
        passed=passed,
        score_delta=0 if passed else -70,
        message=(
            "Совпадений с указанными аллергиями не найдено."
            if passed
            else f"Обнаружены указанные аллергены: {', '.join(matches)}."
        ),
    )


def _protein_rule(ingredients: list[Ingredient]) -> RuleResult:
    leading_ingredients = ingredients[:3]
    has_leading_animal_protein = any(
        item.predicted_category == Ingredient.Category.ANIMAL_PROTEIN
        for item in leading_ingredients
    )

    return RuleResult(
        code="leading_animal_protein",
        passed=has_leading_animal_protein,
        score_delta=0,
        message=(
            "В начале состава указан источник животного белка."
            if has_leading_animal_protein
            else "Источник животного белка расположен не в первых трех позициях."
        ),
        section="composition",
        level="positive" if has_leading_animal_protein else "warning",
    )


def _grain_load_rule(ingredients: list[Ingredient]) -> RuleResult:
    leading_ingredients = ingredients[:4]
    grain_or_plant_count = sum(
        item.predicted_category
        in {Ingredient.Category.GRAIN, Ingredient.Category.PLANT_PROTEIN}
        for item in leading_ingredients
    )
    animal_protein_count = sum(
        item.predicted_category == Ingredient.Category.ANIMAL_PROTEIN
        for item in leading_ingredients
    )
    is_grain_heavy = grain_or_plant_count >= 3 and animal_protein_count == 0

    return RuleResult(
        code="grain_load",
        passed=not is_grain_heavy,
        score_delta=0,
        message=(
            "Начало состава преимущественно состоит из зерновых или растительных белков."
            if is_grain_heavy
            else "В начале состава не выявлено выраженного преобладания зерновых компонентов."
        ),
        section="composition",
        level="warning" if is_grain_heavy else "positive",
    )


def _life_stage_rule(pet: Pet, food: Food) -> RuleResult:
    age_years = (date.today() - pet.birth_date).days / 365.25
    breed_profile = get_breed_profile(pet)

    if age_years < 1:
        expected_stage = Food.LifeStage.JUNIOR
    elif age_years >= breed_profile.senior_age_years:
        expected_stage = Food.LifeStage.SENIOR
    else:
        expected_stage = Food.LifeStage.ADULT

    passed = food.life_stage in {Food.LifeStage.ALL, expected_stage}

    if food.life_stage == expected_stage:
        score_delta = 2
        message = "Возрастная категория корма точно соответствует профилю."
    elif food.life_stage == Food.LifeStage.ALL:
        score_delta = 0
        message = "Корм заявлен для всех возрастных категорий."
    else:
        score_delta = -15
        message = "Возрастная категория корма не соответствует профилю."

    return RuleResult(
        code="life_stage",
        passed=passed,
        score_delta=score_delta,
        message=message,
    )


def _feeding_purpose_rule(food: Food) -> RuleResult:
    if food.feeding_purpose == Food.FeedingPurpose.COMPLETE:
        return RuleResult(
            code="feeding_purpose",
            passed=True,
            score_delta=0,
            message="Корм заявлен как полнорационный и может быть основой рациона.",
            level="positive",
        )

    if food.feeding_purpose == Food.FeedingPurpose.TREAT:
        message = "Продукт отмечен как лакомство и не заменяет основной рацион."
    elif food.feeding_purpose == Food.FeedingPurpose.COMPLEMENTARY:
        message = "Продукт отмечен как дополнительный и не заменяет основной рацион."
    else:
        message = "Полнорационность не указана, поэтому роль основного рациона не подтверждена."

    return RuleResult(
        code="feeding_purpose",
        passed=False,
        score_delta=0,
        message=message,
        level="warning",
    )


def _breed_size_rule(pet: Pet, food: Food) -> RuleResult:
    if pet.species == Pet.Species.CAT:
        return RuleResult(
            code="breed_size",
            passed=True,
            score_delta=0,
            message="Размер породы не ограничивает выбранный корм для кошек.",
        )

    breed_profile = get_breed_profile(pet)
    passed = food.target_size in {
        Food.TargetSize.ANY,
        breed_profile.size,
    }

    if food.target_size == breed_profile.size:
        score_delta = 2
        message = "Размер породы точно соответствует назначению корма."
    elif food.target_size == Food.TargetSize.ANY:
        score_delta = 0
        message = "На упаковке нет ограничения по размеру породы."
    else:
        score_delta = -10
        message = "Размер породы не соответствует назначению корма."

    return RuleResult(
        code="breed_size",
        passed=passed,
        score_delta=score_delta,
        message=message,
    )


def _neutered_rule(pet: Pet, food: Food) -> RuleResult:
    if not pet.is_neutered:
        return RuleResult(
            code="neutered_profile",
            passed=True,
            score_delta=0,
            message="Специальная формула для стерилизованных животных не требуется.",
        )

    return RuleResult(
        code="neutered_profile",
        passed=True,
        score_delta=2 if food.is_for_neutered else 0,
        message=(
            "Формула корма учитывает стерилизацию."
            if food.is_for_neutered
            else "Отдельная маркировка для стерилизованных животных не указана; это не считается несоответствием."
        ),
    )


def _condition_rule(pet: Pet, food: Food) -> RuleResult:
    condition_names = [condition.name.lower() for condition in pet.conditions.all()]
    expected_profiles = _expected_profiles(condition_names)

    if not condition_names:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=0,
            message="Дополнительные ограничения по профилю здоровья не указаны.",
        )

    if not expected_profiles:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=0,
            message="Для указанных особенностей нет отдельного правила состава.",
        )

    if Food.DietaryProfile.JOINT_SUPPORT in expected_profiles:
        return _joint_support_rule(food)

    passed = food.dietary_profile in expected_profiles
    return RuleResult(
        code="condition_profile",
        passed=passed,
        score_delta=8 if passed else -20,
        message=(
            "Маркировка назначения совпадает с особенностями здоровья; "
            "сила вывода зависит от указанных на упаковке показателей."
            if passed
            else "Назначение корма не совпадает с указанными особенностями здоровья."
        ),
    )


def _joint_support_rule(food: Food) -> RuleResult:
    label_text = food.composition_text.lower()
    nutrients = food.declared_nutrients or {}
    markers = []

    if "epa_dha" in nutrients or "epa/dha" in label_text:
        markers.append("EPA/DHA")
    if "рыбий жир" in label_text:
        markers.append("рыбий жир")
    if "зеленогуб" in label_text or "glm" in label_text:
        markers.append("зеленогубый моллюск")
    if "glucosamine" in nutrients or "глюкозамин" in label_text:
        markers.append("глюкозамин")
    if "chondroitin" in nutrients or "хондроитин" in label_text:
        markers.append("хондроитин")

    unique_markers = list(dict.fromkeys(markers))

    profile_matches = food.dietary_profile == Food.DietaryProfile.JOINT_SUPPORT

    if len(unique_markers) >= 3 and profile_matches:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=15,
            message=(
                "Назначение рациона совпадает с суставным профилем. "
                "Состав подтверждают компоненты: "
                f"{', '.join(unique_markers)}."
            ),
        )

    if len(unique_markers) >= 3:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=10,
            message=(
                "Состав содержит выраженную комбинацию компонентов для поддержки суставов: "
                f"{', '.join(unique_markers)}."
            ),
        )

    if len(unique_markers) == 2:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=10 if profile_matches else 5,
            message=f"Найдены компоненты поддержки суставов: {', '.join(unique_markers)}.",
        )

    if len(unique_markers) == 1 and profile_matches:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=3,
            message=(
                "Рацион заявлен для поддержки суставов, но из подтверждающих "
                f"компонентов найден только один: {unique_markers[0]}."
            ),
            level="warning",
        )

    if profile_matches:
        return RuleResult(
            code="condition_profile",
            passed=True,
            score_delta=0,
            message=(
                "Указана суставная направленность, но состав и показатели пока "
                "не подтверждают её независимо от маркировки."
            ),
            level="warning",
        )

    return RuleResult(
        code="condition_profile",
        passed=False,
        score_delta=-20,
        message="В составе не найдено сочетание компонентов для поддержки суставов.",
    )


def _level_from_delta(score_delta: int) -> str:
    if score_delta > 0:
        return "positive"
    if score_delta < 0:
        return "critical"
    return "neutral"


def _calculate_compatibility_score(
    pet: Pet,
    food: Food,
    rules: list[RuleResult],
) -> tuple[int, list[dict]]:
    rules_by_code = {rule.code: rule for rule in rules}
    criteria = []

    def add_criterion(code, label, maximum, earned, explanation):
        criteria.append(
            {
                "code": code,
                "label": label,
                "earned": earned,
                "maximum": maximum,
                "explanation": explanation,
            }
        )

    species_rule = rules_by_code["species_match"]
    add_criterion(
        "species",
        "Вид животного",
        30,
        30 if species_rule.passed else 0,
        species_rule.message,
    )

    life_stage_rule = rules_by_code["life_stage"]
    add_criterion(
        "life_stage",
        "Возрастное назначение",
        20,
        20 if life_stage_rule.passed else 0,
        life_stage_rule.message,
    )

    purpose_rule = rules_by_code["feeding_purpose"]
    add_criterion(
        "feeding_purpose",
        "Роль основного рациона",
        25,
        25 if purpose_rule.passed else 0,
        purpose_rule.message,
    )

    if pet.allergies.exists():
        allergy_rule = rules_by_code["allergy_check"]
        add_criterion(
            "allergies",
            "Указанные аллергии",
            25,
            25 if allergy_rule.passed else 0,
            allergy_rule.message,
        )

    condition_names = [condition.name.lower() for condition in pet.conditions.all()]
    if _expected_profiles(condition_names):
        condition_rule = rules_by_code["condition_profile"]
        if condition_rule.score_delta >= 15:
            condition_points = 25
        elif condition_rule.score_delta >= 10:
            condition_points = 20
        elif condition_rule.score_delta > 0:
            condition_points = 12
        else:
            condition_points = 0

        add_criterion(
            "health_profile",
            "Дополнительная потребность",
            25,
            condition_points,
            condition_rule.message,
        )

    if pet.species == Pet.Species.DOG:
        breed_rule = rules_by_code["breed_size"]
        add_criterion(
            "breed_size",
            "Размер породы",
            10,
            10 if breed_rule.passed else 0,
            breed_rule.message,
        )

    earned_total = sum(item["earned"] for item in criteria)
    maximum_total = sum(item["maximum"] for item in criteria)
    score = round(earned_total / maximum_total * 100) if maximum_total else 0

    if not species_rule.passed:
        score = 0
    elif pet.allergies.exists() and not rules_by_code["allergy_check"].passed:
        score = min(score, 25)

    return score, criteria


def _expected_profiles(condition_names: list[str]) -> set[str]:
    return {
        profile
        for condition in condition_names
        for keyword, profile in CONDITION_PROFILE_KEYWORDS.items()
        if keyword in condition
    }


def _build_usage_guidance(
    pet: Pet,
    food: Food,
    rules: list[RuleResult],
) -> dict:
    nutrients = food.declared_nutrients or {}
    condition_names = [condition.name.lower() for condition in pet.conditions.all()]
    expected_profiles = _expected_profiles(condition_names)
    items = []
    missing_data = []

    has_critical_mismatch = any(
        not rule.passed and rule.code in {"species_match", "allergy_check"}
        for rule in rules
    )

    if has_critical_mismatch:
        role = "avoid"
        title = "Не использовать для этого питомца"
        frequency = "Обнаружено критическое несоответствие вида или указанной аллергии."
    elif food.feeding_purpose == Food.FeedingPurpose.COMPLETE:
        role = "daily"
        title = "Можно рассматривать как основной рацион"
        frequency = "Ежедневно, в пределах рассчитанной суточной энергии."
        items.append(
            _guidance_item(
                "positive",
                "Роль в рационе",
                "На упаковке корм обозначен как полнорационный.",
            )
        )
    elif food.feeding_purpose in {
        Food.FeedingPurpose.COMPLEMENTARY,
        Food.FeedingPurpose.TREAT,
    }:
        role = "limited"
        title = "Использовать только как часть рациона"
        frequency = (
            "Не заменять им основной полнорационный корм; добавки и лакомства "
            "желательно удерживать в пределах 10% суточной энергии."
        )
        items.append(
            _guidance_item(
                "warning",
                "Роль в рационе",
                "Продукт не заявлен как самостоятельный полнорационный рацион.",
            )
        )
    else:
        role = "unknown"
        title = "Нужно уточнить роль корма в рационе"
        frequency = (
            "До уточнения полнорационности не использовать как единственный ежедневный корм."
        )
        missing_data.append("полнорационность продукта")
        items.append(
            _guidance_item(
                "warning",
                "Полнорационность не указана",
                "Список ингредиентов не показывает, покрывает ли корм все потребности.",
            )
        )

    _append_portion_guidance(pet, food, role, items, missing_data)
    _append_moisture_guidance(food, nutrients, items)
    _append_condition_guidance(food, nutrients, expected_profiles, items, missing_data)

    return {
        "role": role,
        "title": title,
        "frequency": frequency,
        "items": items,
        "missing_data": list(dict.fromkeys(missing_data)),
        "evidence": _evidence(food, nutrients, expected_profiles),
    }


def _evidence(food, nutrients, expected_profiles) -> dict:
    evidence_score = _evidence_score(food, nutrients, expected_profiles)
    if evidence_score >= 90:
        return {"score": evidence_score, "level": "high", "label": "высокая · ключевые данные указаны"}
    if evidence_score >= 50:
        return {"score": evidence_score, "level": "medium", "label": "средняя · часть данных отсутствует"}
    return {"score": evidence_score, "level": "low", "label": "низкая · вывод предварительный"}


def _append_portion_guidance(pet, food, role, items, missing_data):
    if food.energy_kcal_per_100g and role == "daily":
        daily_kcal = estimate_daily_energy(pet).daily_kcal
        grams = round(daily_kcal / float(food.energy_kcal_per_100g) * 100)
        items.append(
            _guidance_item(
                "neutral",
                "Ориентир порции",
                f"Около {grams} г в сутки, если это единственный корм ({daily_kcal} ккал). "
                "Порцию корректируют по динамике веса."
                + _estimated_energy_note(food),
            )
        )
        return

    if not food.energy_kcal_per_100g:
        missing_data.append("калорийность на 100 г")
        items.append(
            _guidance_item(
                "neutral",
                "Порция не рассчитана",
                "Для расчёта граммов в сутки нужна калорийность с упаковки.",
            )
        )


def _append_moisture_guidance(food, nutrients, items):
    moisture = _nutrient_value(nutrients, "moisture", "%")
    is_wet = food.food_form == Food.FoodForm.WET or (moisture is not None and moisture >= 60)

    if is_wet:
        detail = (
            f"Влажность {moisture:g}% увеличивает поступление воды с пищей."
            if moisture is not None
            else "Влажный формат увеличивает поступление воды с пищей."
        )
        items.append(_guidance_item("positive", "Поступление воды", detail))


def _append_condition_guidance(food, nutrients, expected_profiles, items, missing_data):
    if Food.DietaryProfile.RENAL in expected_profiles:
        phosphorus = _nutrient_value(nutrients, "phosphorus", "%")
        moisture = _nutrient_value(nutrients, "moisture", "%")

        if phosphorus is None:
            missing_data.append("фосфор для оценки почечного профиля")
            items.append(
                _guidance_item(
                    "warning",
                    "Почечный профиль не подтверждён",
                    "Фосфор не указан, поэтому по этой этикетке нельзя оценить пригодность при заболевании почек.",
                )
            )
        else:
            detail = f"Фосфор указан: {phosphorus:g}% в исходном продукте."
            dry_matter = _to_dry_matter(phosphorus, moisture)
            if dry_matter is not None:
                detail += f" Это примерно {dry_matter:.2f}% в пересчёте на сухое вещество."
            items.append(
                _guidance_item(
                    "neutral",
                    "Данные для почечного профиля",
                    detail + " Само наличие числа ещё не подтверждает лечебное назначение.",
                )
            )

    if Food.DietaryProfile.JOINT_SUPPORT in expected_profiles:
        marker_count = sum(
            marker in food.composition_text.lower()
            for marker in ("epa/dha", "рыбий жир", "зеленогуб", "глюкозамин", "хондроитин")
        )
        if marker_count < 2:
            missing_data.append("подтверждающие показатели суставного профиля")
            items.append(
                _guidance_item(
                    "warning",
                    "Поддержка суставов",
                    "Маркировки недостаточно: в доступных данных нет сочетания подтверждающих компонентов.",
                )
            )

    if (
        Food.DietaryProfile.WEIGHT_CONTROL in expected_profiles or food.is_for_neutered
    ) and not food.energy_kcal_per_100g:
        missing_data.append("калорийность для контроля веса")


def _estimated_energy_note(food: Food) -> str:
    if not food.energy_is_estimated:
        return ""
    return (
        f" Калорийность ({float(food.energy_kcal_per_100g):g} ккал/100 г) на упаковке не указана "
        "и рассчитана по анализу (белок, жир, зола, клетчатка, влага), погрешность около 10%."
    )


def _evidence_score(food, nutrients, expected_profiles) -> int:
    # это полнота исходных данных, а не качество корма. Высокий уровень
    # требует не только текста состава, но и ключевых числовых показателей
    score = 20 if food.composition_text.strip() else 0
    score += 15 if food.feeding_purpose != Food.FeedingPurpose.UNKNOWN else 0
    score += 10 if food.food_form != Food.FoodForm.UNKNOWN else 0
    if food.energy_kcal_per_100g:
        score += 6 if food.energy_is_estimated else 10
    score += sum(10 for key in ("protein", "fat", "moisture") if key in nutrients)
    score += sum(5 for key in ("calcium", "phosphorus") if key in nutrients)

    if Food.DietaryProfile.RENAL in expected_profiles:
        score += 5 if "phosphorus" in nutrients else 0
    elif Food.DietaryProfile.JOINT_SUPPORT in expected_profiles:
        text = food.composition_text.lower()
        score += 5 if any(
            marker in text
            for marker in ("epa/dha", "рыбий жир", "зеленогуб", "глюкозамин", "хондроитин")
        ) else 0
    else:
        score += 5

    return min(100, score)


def _nutrient_value(nutrients, key, expected_unit):
    nutrient = nutrients.get(key)
    if not nutrient or nutrient.get("unit") != expected_unit:
        return None
    return float(nutrient["value"])


def _to_dry_matter(value, moisture):
    if moisture is None or moisture >= 100:
        return None
    return value / (100 - moisture) * 100


def _guidance_item(level, title, text):
    return {"level": level, "title": title, "text": text}


def _build_analysis_report(
    pet: Pet, food: Food, rules: list[RuleResult], ingredients: list[Ingredient]
) -> dict:
    rules_by_code = {rule.code: rule for rule in rules}
    condition_names = [condition.name.lower() for condition in pet.conditions.all()]
    base_metric = _main_ration_metric(food, rules_by_code)
    nutrient_metric = _nutrient_metric(pet.species, _pet_life_stage(pet), food)
    composition = composition_metric(ingredients, pet.species)
    safety = safety_metric(food, ingredients, pet.species)
    mineral_metric = _mineral_metric(food, condition_names)
    personal_metric = _personal_metric(pet, food, rules_by_code)
    special_support_metric = _special_support_metric(pet, rules_by_code)
    metrics = [
        base_metric,
        personal_metric,
        special_support_metric,
        nutrient_metric,
        composition,
        safety,
        mineral_metric,
    ]
    missing = missing_data(food, ingredients, pet.species, _expected_profiles(condition_names))

    if safety["status"] == "poor" and safety["score"] == 0:
        tone = "critical"
        title = "В составе есть опасный для питомца компонент"
        summary = "Подробности — в «Безопасности и спорных добавках»."
    elif base_metric["status"] == "poor" or not rules_by_code["allergy_check"].passed:
        tone = "critical"
        title = "Корм не подходит выбранному питомцу"
        summary = "Обнаружено базовое ограничение, которое нельзя перекрыть другими показателями."
    elif special_support_metric["status"] == "poor":
        tone = "warning"
        title = "Базово подходит, но потребность питомца не подтверждена"
        summary = (
            "Корм может выполнять роль обычного рациона, но не соответствует "
            "дополнительной потребности из профиля питомца."
        )
    elif nutrient_metric["status"] == "poor" or mineral_metric["status"] == "poor":
        tone = "warning"
        title = "Есть вопросы к заявленным показателям"
        summary = "Питательный профиль или минеральный баланс требует внимания."
    elif composition["status"] == "poor":
        tone = "warning"
        title = "Белок и жир приемлемы, но сырьё описано слишком общо"
        nutrient_facts = " ".join(
            detail for detail in nutrient_metric["details"]
            if detail.startswith(("Белок:", "Жир:"))
        )
        summary = (
            (nutrient_facts + " " if nutrient_facts else "")
            + "При этом производитель использует общие названия сырья или указал добавленный сахар. "
            "Конкретные замечания перечислены в «Прозрачности состава»."
        )
    elif any(metric["status"] == "unknown" for metric in (base_metric, nutrient_metric, mineral_metric)):
        tone = "neutral"
        title = "Базово подходит, но данных для полного анализа мало"
        summary = "Заполните недостающие показатели, чтобы вывод стал точнее."
    else:
        tone = "positive"
        title = "Подходит по доступным данным"
        summary = "Критических несовпадений в применимых проверках не найдено."

    return {
        "title": title,
        "summary": summary,
        "tone": tone,
        "metrics": metrics,
        "missing": missing,
    }


def evaluate_food_general(food: Food) -> RecommendationResult:
    """Анализ корма без питомца: вид и возраст берутся из маркировки корма,
    персональные проверки (аллергии, болезни, порция) не выполняются."""
    ingredients = list(food.ingredients.all())
    species = food.target_species
    stage = food.life_stage if food.life_stage in (Food.LifeStage.JUNIOR, Food.LifeStage.SENIOR) else Food.LifeStage.ADULT

    label = _label_metric(food)
    nutrient_metric = _nutrient_metric(species, stage, food)
    composition = composition_metric(ingredients, species)
    safety = safety_metric(food, ingredients, species)
    mineral_metric = _mineral_metric(food, [])
    metrics = [label, nutrient_metric, composition, safety, mineral_metric]
    missing = missing_data(food, ingredients, species, set())

    if safety["status"] == "poor" and safety["score"] == 0:
        tone, title = "critical", "В составе есть опасный для этого вида компонент"
        summary = "Подробности — в «Безопасности и спорных добавках»."
    elif nutrient_metric["status"] == "poor" or mineral_metric["status"] == "poor":
        tone, title = "warning", "Есть вопросы к заявленным показателям"
        summary = "Питательный профиль или минеральный баланс требует внимания."
    elif composition["status"] == "poor" or safety["status"] == "poor":
        tone, title = "warning", "Основные показатели приемлемы, но к составу есть вопросы"
        problems = [f"«{metric['label']}»" for metric in (composition, safety) if metric["status"] == "poor"]
        nutrient_facts = " ".join(
            detail for detail in nutrient_metric["details"]
            if detail.startswith(("Белок:", "Жир:"))
        )
        summary = (nutrient_facts + " " if nutrient_facts else "") + "Замечания перечислены в " + " и ".join(problems) + "."
    elif label["status"] != "good" or missing:
        tone, title = "neutral", "Оценка по доступным данным, но их не хватает"
        summary = "Ниже — что именно не указано и зачем это нужно."
    else:
        tone, title = "positive", "По этикетке вопросов нет"
        summary = "Критичных находок в проверках не найдено."

    scored = [metric["score"] for metric in metrics if metric["score"] is not None]
    score = round(sum(scored) / len(scored)) if scored else 0
    verdict = "unsuitable" if tone == "critical" else ("suitable" if tone == "positive" else "conditional")
    usage_guidance = {
        "role": "daily" if food.feeding_purpose == Food.FeedingPurpose.COMPLETE else (
            "limited" if food.feeding_purpose in {Food.FeedingPurpose.COMPLEMENTARY, Food.FeedingPurpose.TREAT} else "unknown"
        ),
        "title": "Как использовать — зависит от питомца",
        "frequency": "Выберите питомца, чтобы рассчитать порцию и проверить аллергии и особенности здоровья.",
        "items": [
            _guidance_item(
                "neutral",
                "Калорийность",
                f"{float(food.energy_kcal_per_100g):g} ккал/100 г." + _estimated_energy_note(food)
                if food.energy_kcal_per_100g
                else "Не указана и не рассчитана — для порции нужна калорийность или полный анализ.",
            )
        ],
        "missing_data": [item["item"] for item in missing],
        "evidence": _evidence(food, food.declared_nutrients or {}, set()),
    }
    report = {"title": title, "summary": summary, "tone": tone, "metrics": metrics, "missing": missing}
    return RecommendationResult(score, verdict, summary, [], usage_guidance, [], report)


def _label_metric(food: Food) -> dict:
    details = []
    score = 0
    if food.feeding_purpose == Food.FeedingPurpose.COMPLETE:
        score += 60
        details.append("Плюс: заявлен как полнорационный — может быть основой рациона.")
    elif food.feeding_purpose == Food.FeedingPurpose.UNKNOWN:
        details.append("Не указано, полнорационный ли корм — основой рациона его считать нельзя.")
    else:
        score += 30
        details.append("Дополнительный корм или лакомство — не более 10% суточной энергии.")
    if food.life_stage != Food.LifeStage.ALL:
        score += 20
        details.append(f"Возрастное назначение указано: {food.get_life_stage_display().lower()}.")
    else:
        score += 20
        details.append("Заявлен для всех возрастов.")
    if food.food_form != Food.FoodForm.UNKNOWN:
        score += 20
        details.append(f"Форма: {food.get_food_form_display().lower()}.")
    else:
        details.append("Форма корма (сухой/влажный) не указана.")
    status = _metric_status(score)
    if score == 100:
        summary = "Маркировка полная: роль, возраст и форма указаны."
    elif status == "poor":
        summary = "По маркировке нельзя понять роль корма в рационе."
    else:
        summary = "Маркировка неполная — чего не хватает, видно в пунктах ниже."
    return _metric("main_ration", "Маркировка и роль в рационе", score, status, summary, details)


# что не указано на этикетке и зачем это нужно — отдельным списком, чтобы
# «мало данных» не путали с «плохим кормом»
def missing_data(food: Food, ingredients: list[Ingredient], species: str, expected_profiles: set[str]) -> list[dict]:
    nutrients = food.declared_nutrients or {}
    missing = []

    def need(condition, item, why):
        if condition:
            missing.append({"item": item, "why": why})

    need(not ingredients, "список ингредиентов", "без него не проверить аллергены, прозрачность и опасные добавки")
    need(_nutrient_percent(nutrients, "protein") is None, "белок", "основа питательного профиля")
    need(_nutrient_percent(nutrients, "fat") is None, "жир", "основа питательного профиля и калорийности")
    need(
        _nutrient_percent(nutrients, "moisture") is None,
        "влажность",
        "без неё нельзя пересчитать показатели на сухое вещество и честно сравнить с другими кормами",
    )
    need(_nutrient_percent(nutrients, "ash") is None, "зола", "нужна для расчёта углеводов и калорийности")
    need(_nutrient_percent(nutrients, "fiber") is None, "клетчатка", "нужна для расчёта углеводов и калорийности")
    need(_nutrient_percent(nutrients, "calcium") is None, "кальций", "соотношение кальция и фосфора")
    need(
        _nutrient_percent(nutrients, "phosphorus") is None,
        "фосфор",
        "соотношение кальция и фосфора; при болезни почек — главный показатель",
    )
    need(
        not food.energy_kcal_per_100g,
        "калорийность",
        "без неё и без полного анализа не рассчитать порцию",
    )
    need(
        food.feeding_purpose == Food.FeedingPurpose.UNKNOWN,
        "полнорационность",
        "только полнорационный корм может быть единственной едой",
    )
    need(
        species == "cat" and not food.additives_text,
        "список добавок",
        "нужен, чтобы проверить таурин — для кошек он обязателен",
    )
    need(
        Food.DietaryProfile.URINARY in expected_profiles
        and (_nutrient_percent(nutrients, "magnesium") is None),
        "магний",
        "для оценки корма при мочекаменной болезни",
    )
    return missing


def _main_ration_metric(food: Food, rules_by_code: dict[str, RuleResult]) -> dict:
    species_rule = rules_by_code["species_match"]
    life_stage_rule = rules_by_code["life_stage"]
    purpose_rule = rules_by_code["feeding_purpose"]
    breed_rule = rules_by_code["breed_size"]
    score = (
        (40 if species_rule.passed else 0)
        + (25 if life_stage_rule.passed else 0)
        + (35 if purpose_rule.passed else 0)
    )

    if not species_rule.passed or score < 50:
        status = "poor"
        summary = "Не подходит для ежедневного основного кормления."
    elif score < 100 or not breed_rule.passed:
        status = "mixed"
        summary = "Подходит с ограничениями по возрасту, размеру породы или назначению."
    else:
        status = "good"
        summary = "Подходит по виду, возрасту и роли в рационе."

    return _metric(
        "main_ration",
        "Основной рацион",
        score,
        status,
        summary,
        [
            _rule_detail(species_rule),
            _rule_detail(life_stage_rule),
            _rule_detail(purpose_rule),
        ],
    )


def _nutrient_metric(species: str, stage: str, food: Food) -> dict:
    nutrients = food.declared_nutrients or {}
    protein = _nutrient_percent(nutrients, "protein")
    fat = _nutrient_percent(nutrients, "fat")
    moisture = _nutrient_percent(nutrients, "moisture")
    values = {
        "protein": _dry_matter_percent(protein, moisture),
        "fat": _dry_matter_percent(fat, moisture),
    }

    if values["protein"] is None and values["fat"] is None:
        return _metric(
            "nutrients",
            "Питательный профиль",
            None,
            "unknown",
            "Белок и жир не распознаны.",
            ["Нужны аналитические показатели с упаковки."],
        )

    if species == Pet.Species.CAT:
        protein_minimum = 28.0 if stage == Food.LifeStage.JUNIOR else 25.0
        fat_minimum = 9.0
    else:
        protein_minimum = 25.0 if stage == Food.LifeStage.JUNIOR else 18.0
        fat_minimum = 8.5 if stage == Food.LifeStage.JUNIOR else 5.5

    checks = []
    details = []
    basis = "в сухом веществе" if moisture is not None else "по данным упаковки"
    # 100 — не «выше минимума», а действительно высокий белок: минимум FEDIAF
    # закрывает потребность, но не больше. Для кошек как облигатных хищников
    # ориентир «хорошо» выше, чем для собак
    protein_good = 35.0 if species == Pet.Species.CAT else 26.0
    if values["protein"] is not None:
        checks.append(_graded_score(values["protein"], protein_minimum, protein_good))
        details.append(
            f"Белок: {values['protein']:.1f}% {basis}; минимум {protein_minimum:g}%, "
            f"высокий — от {protein_good:g}%."
        )
    if values["fat"] is not None:
        checks.append(_minimum_score(values["fat"], fat_minimum))
        details.append(
            f"Жир: {values['fat']:.1f}% {basis}; ориентир от {fat_minimum:g}%."
        )

    score = round(sum(checks) / len(checks))

    carbs = _carbohydrate_dry_matter(nutrients)
    if carbs is not None:
        details.append(f"Углеводы (БЭВ, расчёт): {carbs:.0f}% в сухом веществе.")
        # кошки переносят углеводы хуже собак; выше ~40% сухого вещества
        # корм строится на крахмале, а не на животном сырье
        if species == Pet.Species.CAT and carbs > 40:
            score = min(score, 65)
            details.append("Минус: для кошки углеводов много — больше 40% сухого вещества.")
    elif _nutrient_percent(nutrients, "protein") is not None:
        details.append("Углеводы не посчитать: нужны белок, жир, клетчатка, зола и влага.")

    ash = _dry_matter_percent(_nutrient_percent(nutrients, "ash"), moisture)
    if ash is not None:
        if ash > 10:
            score = min(score, 85)
            details.append(
                f"Минус: зола {ash:.1f}% в сухом веществе — много; часто признак большого количества костного сырья."
            )
        else:
            details.append(f"Зола: {ash:.1f}% в сухом веществе — в обычных пределах.")
    fiber = _dry_matter_percent(_nutrient_percent(nutrients, "fiber"), moisture)
    if fiber is not None:
        if fiber > 6:
            details.append(
                f"Внимание: клетчатка {fiber:.1f}% в сухом веществе — высокая; уместно для контроля веса, "
                "иначе снижает усвояемость."
            )
        else:
            details.append(f"Клетчатка: {fiber:.1f}% в сухом веществе.")

    status = _metric_status(score)
    if status == "good":
        summary = "Заявленные основные показатели соответствуют базовым ориентирам."
    elif status == "mixed":
        summary = "Часть показателей близка к нижней границе ориентиров."
    else:
        summary = "Есть заявленный показатель ниже базового ориентира."

    return _metric("nutrients", "Питательный профиль", score, status, summary, details)


def _mineral_metric(food: Food, condition_names: list[str]) -> dict:
    nutrients = food.declared_nutrients or {}
    calcium = _nutrient_percent(nutrients, "calcium")
    phosphorus = _nutrient_percent(nutrients, "phosphorus")
    details = []

    if calcium is None or phosphorus is None or phosphorus <= 0:
        missing = []
        if calcium is None:
            missing.append("кальций")
        if phosphorus is None:
            missing.append("фосфор")

        if calcium is None and phosphorus is None:
            summary = (
                "В составе не указаны кальций и фосфор — "
                "соотношение рассчитать нельзя."
            )
        elif calcium is None:
            summary = "В составе не указан кальций — соотношение рассчитать нельзя."
        elif phosphorus is None:
            summary = "В составе не указан фосфор — соотношение рассчитать нельзя."
        else:
            summary = "Фосфор указан как 0 — соотношение рассчитать нельзя."

        return _metric(
            "minerals",
            "Минеральный баланс",
            None,
            "unknown",
            summary,
            [
                f"Не указано: {', '.join(missing)}."
                if missing
                else "Для расчёта значение фосфора должно быть больше нуля."
            ],
        )

    ratio = calcium / phosphorus
    details.append(f"Кальций : фосфор = {ratio:.2f} : 1.")
    if 1.0 <= ratio <= 2.0:
        score = 100
        status = "good"
        summary = "Соотношение кальция и фосфора находится в базовом диапазоне."
    elif 0.8 <= ratio <= 2.2:
        score = 60
        status = "mixed"
        summary = "Соотношение близко к границе базового диапазона."
    else:
        score = 25
        status = "poor"
        summary = "Соотношение кальция и фосфора выходит за базовый диапазон."

    expected_profiles = _expected_profiles(condition_names)
    if Food.DietaryProfile.RENAL in expected_profiles:
        details.append(
            "Для почечного профиля одного соотношения недостаточно: важны абсолютный фосфор и стадия заболевания."
        )

    return _metric("minerals", "Минеральный баланс", score, status, summary, details)


def _personal_metric(
    pet: Pet,
    food: Food,
    rules_by_code: dict[str, RuleResult],
) -> dict:
    allergy_rule = rules_by_code["allergy_check"]
    details = [_rule_detail(allergy_rule)]
    if not allergy_rule.passed:
        return _metric(
            "personal",
            "Персональное соответствие",
            0,
            "poor",
            "Найдено критическое совпадение с аллергией.",
            details,
        )

    score = 100
    if pet.is_neutered and not food.energy_kcal_per_100g:
        score = min(score, 75)
        details.append("Для контроля порции не хватает калорийности корма.")
    elif food.energy_kcal_per_100g:
        estimate = estimate_daily_energy(pet)
        grams = round(estimate.daily_kcal / float(food.energy_kcal_per_100g) * 100)
        details.append(
            f"Ориентир при кормлении только этим продуктом: около {grams} г/сутки."
            + _estimated_energy_note(food)
        )

    status = _metric_status(score)
    if score == 100:
        summary = "Явных персональных ограничений не найдено."
    else:
        summary = "Ограничений не найдено, но для точной порции не хватает данных."
    return _metric("personal", "Персональное соответствие", score, status, summary, details)


def _special_support_metric(
    pet: Pet,
    rules_by_code: dict[str, RuleResult],
) -> dict:
    condition_names = [condition.name.lower() for condition in pet.conditions.all()]
    if not _expected_profiles(condition_names):
        return _metric(
            "special_support",
            "Специальная поддержка",
            None,
            "not_applicable",
            "В профиле питомца нет особенности, для которой проверяется специальный состав.",
            [],
        )

    condition_rule = rules_by_code["condition_profile"]
    score = _condition_support_score(condition_rule)
    status = _metric_status(score)
    if score < 50:
        summary = "Поддержка особенности здоровья составом не подтверждена."
    elif score < 80:
        summary = "Найдены отдельные компоненты специальной поддержки."
    else:
        summary = "Состав соответствует потребности, указанной в профиле питомца."

    return _metric(
        "special_support",
        "Специальная поддержка",
        score,
        status,
        summary,
        [_rule_detail(condition_rule)],
    )


def _condition_support_score(rule: RuleResult) -> int:
    """Перевести результат правила профиля здоровья в понятную шкалу блока."""
    if rule.score_delta >= 15:
        return 100
    if rule.score_delta >= 10:
        return 80
    if rule.score_delta > 0:
        return 55
    if rule.passed:
        return 40
    return 20


def _rule_detail(rule: RuleResult) -> str:
    """Добавить явный визуальный смысл результату отдельной проверки."""
    if rule.level == "warning":
        prefix = "Внимание:"
    elif not rule.passed and rule.code == "allergy_check":
        prefix = "Опасно:"
    elif not rule.passed:
        prefix = "Минус:"
    else:
        prefix = "Плюс:"
    return f"{prefix} {rule.message}"


def _metric(code, label, score, status, summary, details):
    return {
        "code": code,
        "label": label,
        "score": score,
        "status": status,
        "summary": summary,
        "details": details,
    }


def _metric_status(score: int) -> str:
    if score >= 80:
        return "good"
    if score >= 50:
        return "mixed"
    return "poor"


def _graded_score(value: float, minimum: float, good: float) -> int:
    if value >= good:
        return 100
    if value >= minimum:
        # между минимумом и «высоким» — от 70 до 95
        return round(70 + 25 * (value - minimum) / (good - minimum))
    return _minimum_score(value, minimum)


def _carbohydrate_dry_matter(nutrients: dict) -> float | None:
    values = {key: _nutrient_percent(nutrients, key) for key in ("protein", "fat", "fiber", "ash", "moisture")}
    if any(value is None for value in values.values()) or values["moisture"] >= 100:
        return None
    nfe = 100 - sum(values.values())
    if nfe < 0:
        return None
    return nfe / (100 - values["moisture"]) * 100


def _minimum_score(value: float, minimum: float) -> int:
    if value >= minimum:
        return 100
    if value >= minimum * 0.9:
        return 70
    return 30


def _nutrient_percent(nutrients: dict, key: str) -> float | None:
    nutrient = nutrients.get(key)
    if not nutrient:
        return None
    value = float(nutrient["value"])
    unit = str(nutrient.get("unit", "")).lower().replace(" ", "")
    if unit == "%":
        return value
    if unit == "г/кг":
        return value / 10
    if unit == "мг/кг":
        return value / 10_000
    return None


def _dry_matter_percent(value: float | None, moisture: float | None) -> float | None:
    if value is None:
        return None
    if moisture is None or moisture >= 100:
        return value
    return value / (100 - moisture) * 100


def _pet_life_stage(pet: Pet) -> str:
    age_years = (date.today() - pet.birth_date).days / 365.25
    if age_years < 1:
        return Food.LifeStage.JUNIOR
    if age_years >= get_breed_profile(pet).senior_age_years:
        return Food.LifeStage.SENIOR
    return Food.LifeStage.ADULT


def _allergen_aliases(allergy_name: str) -> set[str]:
    normalized = allergy_name.strip().lower()
    aliases = {normalized}

    known_aliases = {
        "курица": {"куриц", "птиц"},
        "говядина": {"говяд"},
        "рыба": {"рыб"},
        "пшеница": {"пшениц", "пшенич"},
        "кукуруза": {"кукуруз"},
        "соя": {"соев", "соя"},
    }
    aliases.update(known_aliases.get(normalized, set()))
    return aliases


CONDITION_PROFILE_KEYWORDS = {
    "лишний вес": Food.DietaryProfile.WEIGHT_CONTROL,
    "ожир": Food.DietaryProfile.WEIGHT_CONTROL,
    "аллерг": Food.DietaryProfile.HYPOALLERGENIC,
    "неперенос": Food.DietaryProfile.HYPOALLERGENIC,
    "пищевар": Food.DietaryProfile.SENSITIVE_DIGESTION,
    "желуд": Food.DietaryProfile.SENSITIVE_DIGESTION,
    "мочекамен": Food.DietaryProfile.URINARY,
    "мкб": Food.DietaryProfile.URINARY,
    "мочев": Food.DietaryProfile.URINARY,
    "струвит": Food.DietaryProfile.URINARY,
    "оксалат": Food.DietaryProfile.URINARY,
    "почеч": Food.DietaryProfile.RENAL,
    "почек": Food.DietaryProfile.RENAL,
    "почк": Food.DietaryProfile.RENAL,
    "хбп": Food.DietaryProfile.RENAL,
    "сустав": Food.DietaryProfile.JOINT_SUPPORT,
    "артрит": Food.DietaryProfile.JOINT_SUPPORT,
    "артроз": Food.DietaryProfile.JOINT_SUPPORT,
    "подвижност": Food.DietaryProfile.JOINT_SUPPORT,
    "опорно": Food.DietaryProfile.JOINT_SUPPORT,
    "остеохондродисплаз": Food.DietaryProfile.JOINT_SUPPORT,
    "остеохондроз": Food.DietaryProfile.JOINT_SUPPORT,
    "дисплаз": Food.DietaryProfile.JOINT_SUPPORT,
    "кож": Food.DietaryProfile.SKIN_COAT,
    "шерст": Food.DietaryProfile.SKIN_COAT,
    "дермат": Food.DietaryProfile.SKIN_COAT,
    "комк": Food.DietaryProfile.HAIRBALL,
    "зуб": Food.DietaryProfile.DENTAL,
    "десн": Food.DietaryProfile.DENTAL,
    "дёсн": Food.DietaryProfile.DENTAL,
    "стомат": Food.DietaryProfile.DENTAL,
    "серд": Food.DietaryProfile.CARDIAC,
    "кардио": Food.DietaryProfile.CARDIAC,
    "диабет": Food.DietaryProfile.DIABETIC,
    "глюкоз": Food.DietaryProfile.DIABETIC,
    "печен": Food.DietaryProfile.HEPATIC,
    "гепат": Food.DietaryProfile.HEPATIC,
}
