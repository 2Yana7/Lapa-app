"""Безопасность и спорные добавки.

Опасные для вида компоненты (пропиленгликоль кошкам, ксилит и виноград
собакам, лук и чеснок обоим) обнуляют показатель. Спорные, но разрешённые
добавки (синтетические антиоксиданты, соль в начале состава) снижают его, а
добавки с противоречивыми данными (каррагинан) показываются без снижения —
чтобы владелец знал, на что смотреть.
"""

import re

from apps.nutrition.models import Food, Ingredient

# (шаблон, для кого критично, текст)
DANGEROUS = (
    (
        re.compile(r"пропиленгликол|[eе]\s?1520(?!\d)", re.IGNORECASE),
        {"cat"},
        "пропиленгликоль (E1520): в кормах для кошек запрещён в ЕС — вызывает повреждение эритроцитов (тельца Гейнца)",
    ),
    (
        re.compile(r"ксилит|[eе]\s?967(?!\d)", re.IGNORECASE),
        {"dog"},
        "ксилит (E967): для собак токсичен даже в малых дозах — резкое падение сахара в крови, поражение печени",
    ),
    (
        re.compile(r"виноград|изюм", re.IGNORECASE),
        {"dog"},
        "виноград или изюм: у собак могут вызвать острую почечную недостаточность",
    ),
    (
        re.compile(r"\bлук(?!овиц)\b|\bчеснок|\bчеснока", re.IGNORECASE),
        {"cat", "dog"},
        "лук или чеснок: соединения рода Allium разрушают эритроциты у кошек и собак",
    ),
    (
        re.compile(r"какао|шоколад|кофеин", re.IGNORECASE),
        {"cat", "dog"},
        "какао, шоколад или кофеин: теобромин и кофеин токсичны для кошек и собак",
    ),
)

CONTROVERSIAL = (
    (re.compile(r"\bbha\b|[eе]\s?320(?!\d)|бутилгидроксианизол", re.IGNORECASE), "BHA (E320)"),
    (re.compile(r"\bbht\b|[eе]\s?321(?!\d)|бутилгидрокситолуол", re.IGNORECASE), "BHT (E321)"),
    (re.compile(r"этоксихин|ethoxyquin|[eе]\s?324(?!\d)", re.IGNORECASE), "этоксихин (E324)"),
)
NATURAL_ANTIOXIDANTS = re.compile(r"токоферол|розмарин", re.IGNORECASE)
# «витамин E 320 мг» — не E320. Буква E на этикетках бывает и латинской, и кириллической
VITAMIN_E = re.compile(r"витамин\s*[eе]\s*[\d.,]*", re.IGNORECASE)
SALT = re.compile(r"\bсоль\b|хлорид натрия", re.IGNORECASE)
CARRAGEENAN = re.compile(r"каррагинан|[eе]\s?407(?!\d)", re.IGNORECASE)


def safety_metric(food: Food, ingredients: list[Ingredient], species: str) -> dict:
    text = " ".join(
        part for part in (food.composition_text, food.additives_text) if part
    ).lower()
    names = [ingredient.raw_name.lower() for ingredient in ingredients]
    e_numbers_text = VITAMIN_E.sub(" ", text)
    if not text.strip():
        return _metric(None, "unknown", "Состав не распознан — безопасность проверить нельзя.", [])

    score = 100
    details = []
    critical = False

    for pattern, critical_for, message in DANGEROUS:
        if pattern.search(e_numbers_text):
            if species in critical_for:
                critical = True
                details.append(f"Опасно: {message}.")
            else:
                score -= 15
                details.append(f"Внимание: {message}.")

    for pattern, label in CONTROVERSIAL:
        if pattern.search(e_numbers_text):
            score -= 10
            details.append(
                f"Минус: синтетический антиоксидант {label} — разрешён, но спорный; "
                "в лучших кормах вместо него токоферолы или экстракт розмарина."
            )

    if NATURAL_ANTIOXIDANTS.search(text):
        details.append("Плюс: натуральные антиоксиданты (токоферолы, розмарин).")

    if any(SALT.search(name) for name in names[:5]):
        score -= 5
        details.append("Минус: соль в первой пятёрке ингредиентов — её больше, чем нужно для баланса натрия.")

    if CARRAGEENAN.search(e_numbers_text):
        details.append(
            "Внимание: каррагинан (E407) — загуститель влажных кормов; данные о его влиянии на кишечник "
            "противоречивы, на оценку не влияет."
        )

    if species == "cat" and food.additives_text and "таурин" not in text:
        score -= 20
        details.append(
            "Минус: в списке добавок нет таурина. Кошкам он обязателен; в полнорационном корме его "
            "отсутствие — повод проверить упаковку."
        )
    elif species == "cat" and "таурин" in text:
        details.append("Плюс: таурин указан — для кошек он обязателен.")

    if critical:
        return _metric(0, "poor", "Есть компонент, опасный для этого вида животного.", details)

    score = max(score, 0)
    if not details:
        details.append("Опасных для вида компонентов, синтетических антиоксидантов и лишней соли не найдено.")
    if score >= 80:
        status, summary = "good", "Опасных и спорных компонентов не найдено."
    elif score >= 50:
        status, summary = "mixed", "Есть спорные добавки."
    else:
        status, summary = "poor", "Несколько спорных добавок или пропущен обязательный компонент."
    return _metric(score, status, summary, details)


def _metric(score, status, summary, details):
    return {
        "code": "safety",
        "label": "Безопасность и спорные добавки",
        "score": score,
        "status": status,
        "summary": summary,
        "details": details,
    }
