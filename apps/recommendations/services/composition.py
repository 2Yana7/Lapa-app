"""Прозрачность состава: насколько этикетке можно верить и что в ней спрятано.

Это не оценка «полезности». Отдельные ингредиенты и их порядок не доказывают
пригодность корма (см. docs/evidence-based-food-analysis.md), но то, КАК
производитель описывает сырьё, говорит о том, сколько он раскрывает. Каждая
проверка даёт отдельный пункт с объяснением — и минусы, и плюсы.
"""

import re

from apps.nutrition.models import Ingredient

GENERIC_CATEGORIES = (
    "мясо и мясные ингредиенты",
    "мясные ингредиенты",
    "мясо и субпродукты",
    "мясо и продукты",
    "рыба и продукты",
    "продукты переработки",
    "побочные продукты",
    "субпродукты животного",
    "мясная мука",
    "мясокостная мука",
    "мука животного происхождения",
    "злаки",
    "зерновые",
    "растительные белковые экстракты",
    "экстракт растительного белка",
    "растительного происхождения",
    "овощи",
)

SUGAR_PATTERN = re.compile(r"\b(?:сахар|сироп|карамел|паток|декстроз|сахароз|фруктоз|глюкоз(?!амин))\w*", re.IGNORECASE)
COLORANT_PATTERN = re.compile(r"красител", re.IGNORECASE)
PERCENT_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
ANIMAL_WORDS = ("мяс", "рыб", "лосос", "тунц", "курин", "кури", "индей", "говяд", "ягнён", "ягнен", "кролик", "утк", "сельд", "печен", "оленин", "баран")
# надпись «с лососем» по правилам маркировки ЕС требует не меньше 4% этого
# сырья; такой процент — не раскрытие состава, а минимум для названия
FLAVOUR_MINIMUM_PERCENT = 4.0

# одно и то же сырьё под разными названиями («горох», «гороховый белок»,
# «гороховая клетчатка») опускает каждую часть ниже по списку, хотя вместе
# её может быть больше, чем мяса
SPLIT_BASES = {
    "горох": "горох",
    "кукуруз": "кукуруза",
    "рис": "рис",
    "пшениц": "пшеница",
    "картоф": "картофель",
    "со": "соя",
    "чечевиц": "чечевица",
    "нут": "нут",
    "ячмен": "ячмень",
    "овс": "овёс",
    "овёс": "овёс",
    "овес": "овёс",
}
SPLIT_PATTERN = re.compile(r"\b(горох|кукуруз|рис(?!к)|пшениц|картоф|со(?=я|и|ев)|чечевиц|нут\b|ячмен|овс|овёс|овес)", re.IGNORECASE)

PLANT_PROTEIN_CONCENTRATES = (
    "гороховый белок",
    "белок гороха",
    "протеин гороха",
    "кукурузный глютен",
    "глютен",
    "соевый белок",
    "белок сои",
    "картофельный белок",
    "белок картофеля",
    "рисовый белок",
)
LEGUMES = ("горох", "чечевиц", "нут", "бобы", "фасол")
GENERIC_FATS = ("животный жир", "жир животного происхождения", "растительное масло", "растительные масла")
OMEGA3_SOURCES = ("рыбий жир", "лососевый жир", "масло лосося", "жир лосося", "льнян", "epa", "dha", "водоросл", "криль")
PREBIOTICS = ("mos", "fos", "инулин", "цикори", "маннан", "пребиотик", "фруктоолигосахар")


def composition_metric(ingredients: list[Ingredient], species: str | None = None) -> dict:
    names = [ingredient.raw_name.lower() for ingredient in ingredients]
    if not names:
        return _metric(None, "unknown", "Состав не распознан.", ["Нужен список ингредиентов с упаковки."])

    score = 100
    details = []

    first = names[0]
    first_is_animal = (
        ingredients[0].predicted_category == Ingredient.Category.ANIMAL_PROTEIN
        or any(word in first for word in ANIMAL_WORDS)
    )

    generic = [name for name in names if any(term in name for term in GENERIC_CATEGORIES)]
    if generic:
        score -= min(45, 15 * len(generic))
        details.append(
            "Минус: обобщённые категории вместо конкретного сырья — "
            + "; ".join(f"«{name}»" for name in generic)
            + ". Что именно и сколько внутри — неизвестно, сырьё может меняться между партиями."
        )
        if generic[0] == first:
            score -= 15
            details.append("Минус: первым ингредиентом стоит обобщённая категория, а не названное мясо или рыба.")
    elif first_is_animal:
        details.append(f"Плюс: первым идёт названное животное сырьё — «{first}».")
    else:
        details.append(f"Внимание: первым идёт не животное сырьё — «{first}».")

    animal_percents = [
        float(match.group(1).replace(",", "."))
        for ingredient in ingredients
        if ingredient.predicted_category == Ingredient.Category.ANIMAL_PROTEIN
        or any(word in ingredient.raw_name.lower() for word in ANIMAL_WORDS)
        for match in PERCENT_PATTERN.finditer(ingredient.raw_name)
    ]
    if not animal_percents:
        score -= 10
        details.append("Минус: не указан процент мяса или рыбы — сколько животного сырья в корме, не раскрыто.")
    elif max(animal_percents) <= FLAVOUR_MINIMUM_PERCENT:
        score -= 10
        details.append(
            f"Минус: процент указан только у «вкусового» сырья ({max(animal_percents):g}%) — это минимум, "
            "нужный для надписи вроде «с лососем»; доля остального мяса не раскрыта."
        )
    else:
        details.append(f"Плюс: доля животного сырья раскрыта (до {max(animal_percents):g}% у отдельного ингредиента).")

    splits: dict[str, list[str]] = {}
    for name in names:
        bases = {SPLIT_BASES.get(match.group(1).lower(), match.group(1).lower()) for match in SPLIT_PATTERN.finditer(name)}
        for base in bases:
            splits.setdefault(base, []).append(name)
    for base, parts in splits.items():
        if len(parts) >= 3:
            score -= 10
            details.append(
                f"Минус: возможное «дробление» — {base} встречается {len(parts)} раза ("
                + "; ".join(f"«{part}»" for part in parts)
                + "). По отдельности части ниже по списку, вместе их может быть больше мяса."
            )

    concentrates = [name for name in names[:5] if any(term in name for term in PLANT_PROTEIN_CONCENTRATES)]
    if concentrates:
        score -= 10
        details.append(
            "Минус: растительный белковый концентрат в первой пятёрке — "
            + "; ".join(f"«{name}»" for name in concentrates)
            + ". Он поднимает цифру белка в анализе, но это не животный белок."
        )

    if species == "dog":
        legumes = [name for name in names[:5] if any(term in name for term in LEGUMES)]
        if legumes:
            details.append(
                "Внимание: бобовые в первой пятёрке ("
                + "; ".join(f"«{name}»" for name in legumes)
                + "). FDA изучает связь беззерновых кормов с большим количеством бобовых и "
                "дилатационной кардиомиопатии у собак; вывод пока не окончательный."
            )

    generic_fats = [name for name in names if any(term in name for term in GENERIC_FATS)]
    if generic_fats:
        score -= 5
        details.append(
            "Минус: жир без указания источника — "
            + "; ".join(f"«{name}»" for name in generic_fats)
            + ". Названный жир (куриный, лососевый) прозрачнее."
        )

    sugars = sorted({match.group(0).lower() for name in names for match in SUGAR_PATTERN.finditer(name)})
    if sugars:
        score -= 20
        details.append(f"Минус: добавлен сахар ({', '.join(sugars)}) — кошкам и собакам он не нужен, это вкусовая добавка.")

    if any(COLORANT_PATTERN.search(name) for name in names):
        score -= 10
        details.append("Минус: есть красители — они нужны владельцу, а не животному.")

    if any(any(term in name for term in OMEGA3_SOURCES) for name in names):
        details.append("Плюс: есть источник омега-3 (рыбий жир, лосось, лён, водоросли).")
    if any(any(term in name for term in PREBIOTICS) for name in names):
        details.append("Плюс: есть пребиотики (MOS, FOS, инулин, цикорий).")

    score = max(score, 0)
    if score >= 80:
        status, summary = "good", "Сырьё названо конкретно, явных признаков скрытого состава нет."
    elif score >= 50:
        status, summary = "mixed", "Часть сырья скрыта за общими формулировками."
    else:
        status, summary = "poor", "Состав описан общими категориями — по этикетке нельзя понять, из чего корм."

    return _metric(score, status, summary, details)


def _metric(score, status, summary, details):
    return {
        "code": "composition",
        "label": "Прозрачность состава",
        "score": score,
        "status": status,
        "summary": summary,
        "details": details,
    }
