import re
from dataclasses import dataclass


SECTION_PATTERN = re.compile(
    r"(?:^|[.\n\r]+)\s*(?:"
    r"(?P<ingredients>ингредиенты|состав|composition|ingredients)"
    r"|(?P<additives>добавки|пищевые\s+добавки|питательные\s+добавки"
    r"|технологические\s+добавки|технические\s+добавки|добавленные\s+вещества|микроэлементы"
    r"|nutritional\s+additives|additives)"
    r"|(?P<nutrients>содержание\s+питательных\s+веществ"
    r"|аналитические\s+компоненты"
    r"|аналитический\s+состав"
    r"|гарантированные\s+показатели"
    r"|гарантируемые\s+показатели"
    r"|питательная(?:\s*\(пищевая\))?\s+ценность"
    r"|пищевая\s+ценность"
    r"|энергетическая\s+ценность|калорийность|метаболизируемая\s+энергия"
    r"|гарантированный\s+анализ"
    # этикетки на английском языке распознаются на телефоне
    r"|analytical\s+constituents|analytical\s+components|guaranteed\s+analysis|typical\s+analysis))"
    r"(?:\s*\([^\n)]*\)|\s+на\s+100\s*г\s*\([^\n)]*\)|\s+мг/кг)?"
    r"\s*(?::|\t|—|-)?\s*",
    flags=re.IGNORECASE | re.MULTILINE,
)

CONTINUATION_PREFIXES = (
    "включая ",
    "в том числе ",
    "изготовлен",
    "источник ",
    "получен",
)

NUTRIENT_NAMES = {
    "белок": ("protein", "Белки"),
    "белк": ("protein", "Белки"),
    "протеин": ("protein", "Белки"),
    "жир": ("fat", "Жиры"),
    "минераль": ("ash", "Минеральные вещества"),
    "зол": ("ash", "Зола"),
    "клетчат": ("fiber", "Клетчатка"),
    "фосфор": ("phosphorus", "Фосфор"),
    "кальц": ("calcium", "Кальций"),
    "влажност": ("moisture", "Влажность"),
    "влага": ("moisture", "Влажность"),
    "epa/dha": ("epa_dha", "EPA/DHA"),
    "глюкозамин": ("glucosamine", "Глюкозамин"),
    "хондроитин": ("chondroitin", "Хондроитин"),
    "таурин": ("taurine", "Таурин"),
    "натрий": ("sodium", "Натрий"),
    "магни": ("magnesium", "Магний"),
    "омега-3": ("omega_3", "Омега-3"),
    "омега-6": ("omega_6", "Омега-6"),
    "омега 3": ("omega_3", "Омега-3"),
    "омега 6": ("omega_6", "Омега-6"),
    "энергет": ("energy", "Энергетическая ценность"),
    # английские названия: «crude protein», «fat content», «crude fibres»…
    "protein": ("protein", "Белки"),
    "fat": ("fat", "Жиры"),
    "oil": ("fat", "Жиры"),
    "ash": ("ash", "Зола"),
    "inorganic matter": ("ash", "Зола"),
    "fibre": ("fiber", "Клетчатка"),
    "fiber": ("fiber", "Клетчатка"),
    "moisture": ("moisture", "Влажность"),
    "calcium": ("calcium", "Кальций"),
    "phosphorus": ("phosphorus", "Фосфор"),
    "magnesium": ("magnesium", "Магний"),
    "sodium": ("sodium", "Натрий"),
    "taurine": ("taurine", "Таурин"),
}


@dataclass(frozen=True)
class ParsedFoodLabel:
    ingredients: list[str]
    additives_text: str
    nutrients: dict[str, dict[str, float | str]]


def parse_food_label(text: str) -> ParsedFoodLabel:
    """разделяет скопированный текст этикетки на состав, добавки и питательные показатели"""
    cleaned = text.strip()
    sections = _extract_sections(cleaned)
    ingredient_text = sections.get("ingredients", cleaned)

    nutrients = _parse_nutrients(
        sections.get("nutrients", ""),
        grams_are_percent=_nutrients_declared_per_100g(cleaned),
    )
    energy = extract_energy_kcal_per_100g(cleaned)
    if energy is not None:
        nutrients["energy"] = {
            "label": "Энергетическая ценность",
            "value": energy,
            "unit": "ккал/100 г",
        }

    return ParsedFoodLabel(
        ingredients=_split_top_level_ingredients(ingredient_text),
        additives_text=re.sub(
            r"\s+",
            " ",
            sections.get("additives", "").strip(" .-"),
        ),
        nutrients=nutrients,
    )


def split_ingredients(composition: str) -> list[str]:
    return parse_food_label(composition).ingredients


def normalize_ingredient(value: str) -> str:
    without_percentage = re.sub(r"\d+(?:[.,]\d+)?\s*%", "", value)
    without_details = re.sub(r"\([^)]*\)", "", without_percentage)
    without_footnotes = without_details.replace("*", "")
    normalized = re.sub(r"\s+", " ", without_footnotes)

    return normalized.strip(" .-")


def _extract_sections(text: str) -> dict[str, str]:
    matches = list(SECTION_PATTERN.finditer(text))

    if not matches:
        return {}

    sections = {}
    for index, match in enumerate(matches):
        section_name = match.lastgroup
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        fragment = text[match.end() : end]
        if section_name in sections:
            sections[section_name] = f"{sections[section_name]} {fragment}"
        else:
            sections[section_name] = fragment

    return sections


def _split_top_level_ingredients(text: str) -> list[str]:
    parts = []
    buffer = []
    parentheses_depth = 0

    for character in text:
        if character == "(":
            parentheses_depth += 1
        elif character == ")" and parentheses_depth:
            parentheses_depth -= 1

        if character in ",;" and parentheses_depth == 0:
            _append_ingredient_part(parts, "".join(buffer))
            buffer = []
        else:
            buffer.append(character)

    _append_ingredient_part(parts, "".join(buffer))
    return parts


def _append_ingredient_part(parts: list[str], value: str) -> None:
    part = re.sub(r"\s+", " ", value).strip(" .-").lower()

    if not part:
        return

    if parts and part.startswith(CONTINUATION_PREFIXES):
        parts[-1] = f"{parts[-1]}, {part}"
        return

    parts.append(part)


def _parse_nutrients(
    text: str,
    grams_are_percent: bool = False,
) -> dict[str, dict[str, float | str]]:
    nutrients = {}
    value_pattern = re.compile(
        r"(?P<label>[A-Za-zА-Яа-яЁё0-9/\-\s]+?)"
        r"(?:\s*[:–—-]\s*|\s+)"
        r"(?P<value>\d+(?:[.,]\d+)?)\s*"
        r"(?P<unit>ккал/100\s*г|ккал|%|мг/кг|г/кг|мг|г|МЕ/кг|ME/кг|МЕ|ME|mg/kg|g/kg|IU/kg|IU|mg|g)?",
        flags=re.IGNORECASE,
    )

    for match in value_pattern.finditer(text):
        raw_label = match.group("label").strip(" .-").lower()
        if "жирные кислоты" in raw_label or "fatty acid" in raw_label:
            continue

        nutrient = next(
            (value for fragment, value in NUTRIENT_NAMES.items() if fragment in raw_label),
            None,
        )

        if nutrient is None:
            continue

        key, label = nutrient
        unit = match.group("unit") or "%"
        # в разделе «на 100 г» любое количество в граммах одновременно
        # является массовой долей в процентах: 1,5 г/100 г = 1,5%
        # это важно не только для белка и жира, но и для кальция/фосфора,
        # по которым рассчитывается минеральный баланс
        if grams_are_percent and unit.lower() == "г":
            unit = "%"

        nutrients[key] = {
            "label": label,
            "value": float(match.group("value").replace(",", ".")),
            "unit": unit,
        }

    omega_pattern = re.compile(
        r"омега\s*[- ]?\s*(?P<kind>[36])"
        r"(?:\s+жирные\s+кислоты)?\s*[:–—-]?\s*"
        r"(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>%|мг/кг|г/кг|мг|г)",
        flags=re.IGNORECASE,
    )
    for match in omega_pattern.finditer(text):
        kind = match.group("kind")
        nutrients[f"omega_{kind}"] = {
            "label": f"Омега-{kind}",
            "value": float(match.group("value").replace(",", ".")),
            "unit": match.group("unit"),
        }

    return nutrients


def _nutrients_declared_per_100g(text: str) -> bool:
    return bool(
        re.search(
            r"(?:содержание\s+питательных\s+веществ|питательная|пищевая)"
            r"[^\n.]{0,80}(?:100\s*г|\(%\))",
            text,
            flags=re.IGNORECASE,
        )
    )



def extract_energy_kcal_per_100g(text: str) -> float | None:
    """Калорийность из текста этикетки, русской или английской.

    Значение на килограмм пересчитывается на 100 г. Если основание рядом не
    напечатано, значение сохраняется как указанное: пользователь всё равно
    увидит его в числовом поле и сможет сверить с упаковкой.
    """
    match = re.search(
        r"(?:энергетическая\s+ценность|калорийность|метаболизируемая\s+энергия|"
        r"metaboli[sz]able\s+energy|energy(?:\s+value)?)"
        r"(?P<context>[^\d\n]{0,60}(?:100\s*[гg]|1\s*(?:кг|kg))?[^\d\n]{0,30})"
        r"(?P<value>\d+(?:[.,]\d+)?)\s*(?:ккал|kcal)"
        r"(?:\s*(?:/|на|per)\s*(?P<basis>100\s*[гg]|1?\s*(?:кг|kg)))?",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    value = float(match.group("value").replace(",", "."))
    basis_text = f"{match.group('context')} {match.group('basis') or ''}".lower()
    per_kilogram = bool(re.search(r"(?:^|\D)1?\s*(?:кг|kg)(?:\D|$)", basis_text))
    return round(value / 10, 1) if per_kilogram else value
