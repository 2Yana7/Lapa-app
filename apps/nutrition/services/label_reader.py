"""Чтение фото этикетки или карточки товара в редактируемый черновик корма.
"""

import hashlib
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from pydantic import BaseModel, Field

from ..models import LabelReadCache
from .energy_estimate import estimate_energy_kcal_per_100g
from .ingredients import NUTRIENT_NAMES, extract_energy_kcal_per_100g, parse_food_label
from .llm_providers import LabelImage, extract_with_fallback, get_provider
from .ocr import MIN_CONFIDENCE, recognize
from .web_import import (
    ImportedFoodPage,
    _infer_feeding_purpose,
    _infer_food_form,
    _infer_life_stage,
    _infer_neutered,
)


SYSTEM_PROMPT = """\
Ты переписываешь данные корма для кошек или собак — с фотографий упаковки
или из текста карточки товара в интернет-магазине.

Правила:
- Переписывай только то, что напечатано на упаковке или написано на странице. Ничего не додумывай.
- brand — марка корма (производитель), а не название магазина.
- feeding_purpose — только если прямо написано «полнорационный», «дополнительный» или «лакомство»; иначе null.
- Если поле отсутствует или не читается, верни null (для списков — пустой список).
- Состав переписывай дословно и в исходном порядке, на языке упаковки.
- Питательные и технологические добавки записывай в additives_text, а не в ingredients_text,
  если на упаковке они вынесены в отдельный раздел.
- Числа анализа бери как на упаковке: проценты в %, минералы в % или мг/кг.
  Если раздел указан на 100 г, значение в граммах преобразуй в проценты:
  например, кальций 1,5 г на 100 г — это 1,5%.
- energy_kcal_per_100g заполняй при формулировках «энергетическая ценность»,
  «калорийность» и «метаболизируемая энергия». ккал/кг пересчитывай на 100 г.
- Не оценивай корм и не давай советов.

Допустимые значения:
- target_species: "cat" или "dog" — по словам «для кошек», «для собак», «котят», «щенков» на упаковке;
- life_stage: "junior", "adult", "senior" или "all";
- feeding_purpose: "complete" (полнорационный), "complementary" (дополнительный), "treat" (лакомство);
- food_form: "dry" или "wet";
- dietary_profile: "standard", "weight_control", "hypoallergenic", "sensitive_digestion",
  "urinary", "renal", "joint_support", "skin_coat", "hairball", "dental", "cardiac",
  "diabetic", "hepatic".
"""

USER_PROMPT = "Перепиши данные этикетки с этих фотографий."
PAGE_PROMPT = (
    "Ниже — видимый текст карточки товара из интернет-магазина (меню, цены и "
    "отзывы могут попадаться — их пропускай). Перепиши данные корма.\n\n"
)


class LabelNutrient(BaseModel):
    name: str = Field(description="Название показателя как на упаковке, например «Белок»")
    value: float
    unit: str = Field(description="Единица: %, мг/кг, г/кг или ккал/100 г")


class LabelTranscription(BaseModel):
    name: str | None
    brand: str | None
    target_species: str | None
    life_stage: str | None
    feeding_purpose: str | None
    food_form: str | None
    dietary_profile: str | None
    is_for_neutered: bool | None
    ingredients_text: str | None = Field(description="Раздел «Состав» дословно")
    additives_text: str | None = Field(description="Раздел «Пищевые добавки» дословно")
    nutrients: list[LabelNutrient]
    energy_kcal_per_100g: float | None
    unreadable: list[str] = Field(description="Что на фото есть, но не читается")


ALLOWED_VALUES = {
    "target_species": {"cat", "dog"},
    "life_stage": {"all", "junior", "adult", "senior"},
    "feeding_purpose": {"unknown", "complete", "complementary", "treat"},
    "food_form": {"unknown", "dry", "wet"},
    "dietary_profile": {
        "standard",
        "weight_control",
        "hypoallergenic",
        "sensitive_digestion",
        "urinary",
        "renal",
        "joint_support",
        "skin_coat",
        "hairball",
        "dental",
        "cardiac",
        "diabetic",
        "hepatic",
    },
}

DEFAULTS = {
    "target_species": "cat",
    "life_stage": "all",
    "feeding_purpose": "unknown",
    "food_form": "unknown",
    "dietary_profile": "standard",
}

PERCENT_NUTRIENTS = {"protein", "fat", "fiber", "ash", "moisture"}


class LabelReadError(RuntimeError):
    pass


# версия нужна, чтобы изменения распознавания не оставляли старый результат в кеше
CACHE_VERSION = "label-v7"

# карточки магазинов меняются (состав, цена, наличие) — перечитываем раз в месяц
PAGE_CACHE_TTL = timedelta(days=30)


def read_label(images: list[LabelImage]) -> dict:
   
    key = CACHE_VERSION + ":photo:" + hashlib.sha256(b"".join(image.data for image in images)).hexdigest()
    cached = _cached(key)
    if cached is not None:
        return cached

    ocr = recognize(images)
    if ocr is not None and ocr.confidence >= MIN_CONFIDENCE:
        transcription = transcription_from_text(ocr.text)
        if is_plausible(transcription) and _has_core_analysis(transcription):
            draft = build_draft(transcription, source_title="Фото этикетки (распознано на сервере, без нейросети)")
            draft["warnings"].insert(
                0,
                "Текст распознан автоматически без нейросети — сверьте цифры анализа с упаковкой.",
            )
            return _store(key, "photo", "ocr", draft)

    transcription, source = _transcribe(USER_PROMPT, images)
    draft = build_draft(transcription, source_title=f"Фото этикетки ({source})")
    return _store(key, "photo", source, draft)


def read_label_text(text: str) -> dict | None:
    """Текст, распознанный на телефоне (ML Kit), → черновик без нейросети.
    None — текст не разобрался; тогда клиент отправит само фото."""
    transcription = transcription_from_text(text)
    if not (is_plausible(transcription) and _has_core_analysis(transcription)):
        return None
    draft = build_draft(transcription, source_title="Фото этикетки (распознано на телефоне)")
    draft["warnings"].insert(0, "Текст распознан на телефоне без нейросети — сверьте цифры анализа с упаковкой.")
    return draft


def read_product_page(page: ImportedFoodPage) -> dict:
    """Разбор карточки магазина нейросетью: правила-парсер ломаются на каждой
    новой вёрстке, а модели всё равно, как размечены разделы."""
    key = CACHE_VERSION + ":page:" + hashlib.sha256(page.source_url.encode()).hexdigest()
    cached = _cached(key, max_age=PAGE_CACHE_TTL)
    if cached is not None:
        return cached

    transcription, source = _transcribe(PAGE_PROMPT + page.page_text, [])
    # для числовых полей сначала используем детерминированный парсер: модель
    # иногда пропускает отдельно стоящую строку «Энергетическая ценность»
    parsed_energy = extract_energy_kcal_per_100g(page.page_text)
    if transcription.energy_kcal_per_100g is None and parsed_energy is not None:
        transcription = transcription.model_copy(
            update={"energy_kcal_per_100g": parsed_energy}
        )
    # роль корма модель иногда «знает» о марке, а не читает со страницы, — а
    # правила за полнорационность дают баллы. Верим ей, только если слово
    # действительно есть в тексте
    if not _mentions_feeding_purpose(page.page_text, transcription.feeding_purpose):
        transcription = transcription.model_copy(update={"feeding_purpose": None})
    draft = build_draft(transcription, source_title=page.source_title)

    # название и карточка товара надёжнее определяют вид животного, чем
    # свободный текст страницы: в меню магазина одновременно встречаются
    # разделы для кошек и собак. Поэтому не позволяем модели заменить уже
    # распознанный парсером вид случайным словом из навигации
    draft["target_species"] = page.target_species
    if page.life_stage != "all":
        draft["life_stage"] = page.life_stage
    if draft["feeding_purpose"] == "treat":
        draft["food_form"] = "unknown"
    elif page.food_form != "unknown":
        draft["food_form"] = page.food_form
    # маркетинговое описание может обещать «поддержку суставов» или
    # «здоровье мочевыделительной системы» обычному корму. Это ещё не делает
    # его специализированным рационом. Профиль определяем по названию и URL
    # карточки, где назначение товара сформулировано явно
    draft["dietary_profile"] = page.dietary_profile
    draft["source_url"] = page.source_url
    draft["name"] = draft["name"] or page.name
    return _store(key, "page", source, draft)


def transcription_from_text(text: str) -> "LabelTranscription":
    """Текст этикетки (из OCR) → та же структура, что отдаёт нейросеть, чтобы
    черновик, предупреждения и проверки работали одинаково."""
    parsed = parse_food_label(text)
    lower = text.lower()
    species = "dog" if any(w in lower for w in ("для собак", "собак", "щенк", " dog", "puppy")) else (
        "cat" if any(w in lower for w in ("для кошек", "кошек", "котят", "котов", " cat", "kitten")) else None
    )
    feeding_purpose = _infer_feeding_purpose(lower)
    food_form = _infer_food_form(lower)
    return LabelTranscription(
        name=None,
        brand=None,
        target_species=species,
        life_stage=_infer_life_stage(lower),
        feeding_purpose=None if feeding_purpose == "unknown" else feeding_purpose,
        food_form=None if food_form == "unknown" else food_form,
        dietary_profile=None,
        is_for_neutered=_infer_neutered(lower) or "стерилиз" in lower,
        ingredients_text=", ".join(parsed.ingredients) or None,
        additives_text=parsed.additives_text or None,
        nutrients=[
            LabelNutrient(name=item["label"], value=item["value"], unit=item["unit"])
            for key, item in parsed.nutrients.items()
            if key != "energy"
        ],
        energy_kcal_per_100g=extract_energy_kcal_per_100g(text),
        unreadable=[],
    )


def _has_core_analysis(transcription: "LabelTranscription") -> bool:
    keys = {_nutrient_key(nutrient.name) for nutrient in transcription.nutrients}
    ingredients = (transcription.ingredients_text or "").split(",")
    return {"protein", "fat"} <= keys and len(ingredients) >= 3


def _cached(key: str, max_age: timedelta | None = None) -> dict | None:
    entry = LabelReadCache.objects.filter(key=key).first()
    if entry is None:
        return None
    if max_age is not None and entry.updated_at < timezone.now() - max_age:
        return None
    return entry.result


def _store(key: str, kind: str, source: str, draft: dict) -> dict:
    LabelReadCache.objects.update_or_create(key=key, defaults={"kind": kind, "source": source, "result": draft})
    return draft


FEEDING_PURPOSE_WORDS = {
    "complete": ("полнорацион", "complete feed", "complete food", "полноценный рацион"),
    "complementary": ("дополнительный корм", "complementary"),
    "treat": ("лакомств", "treat", "снек"),
}


def _mentions_feeding_purpose(text: str, purpose: str | None) -> bool:
    if not purpose:
        return True
    lower = text.lower()
    return (_infer_feeding_purpose(lower) == purpose.strip().lower()
            or any(word in lower for word in FEEDING_PURPOSE_WORDS.get(purpose.strip().lower(), ())))


def _transcribe(prompt: str, images: list[LabelImage]) -> tuple["LabelTranscription", str]:
    provider = get_provider(settings.LLM_PROVIDER)
    primary, fallback = provider.default_models
    models = (
        settings.LLM_LABEL_MODEL or primary,
        settings.LLM_LABEL_FALLBACK_MODEL or fallback,
    )
    transcription, model = extract_with_fallback(
        provider,
        models=models,
        system=SYSTEM_PROMPT,
        prompt=prompt,
        images=images,
        schema=LabelTranscription,
        is_acceptable=is_plausible,
    )
    return transcription, f"{provider.name}: {model}"


def is_plausible(transcription: LabelTranscription) -> bool:
    if not (transcription.ingredients_text or "").strip():
        return False

    percents = [
        nutrient.value
        for nutrient in transcription.nutrients
        if nutrient.unit.strip() == "%"
        and _nutrient_key(nutrient.name) in PERCENT_NUTRIENTS
    ]
    if any(value < 0 or value > 100 for value in percents):
        return False
    if sum(percents) > 100.5:
        return False

    energy = transcription.energy_kcal_per_100g
    return energy is None or 30 <= energy <= 700


def build_draft(transcription: LabelTranscription, source_title: str) -> dict:
    warnings = []

    draft = {"source_url": "", "source_title": source_title}
    draft["name"] = (transcription.name or "").strip()
    draft["brand"] = (transcription.brand or "").strip()

    for field, allowed in ALLOWED_VALUES.items():
        value = (getattr(transcription, field) or "").strip().lower()
        if value in allowed:
            draft[field] = value
        else:
            draft[field] = DEFAULTS[field]
            if field == "target_species":
                warnings.append("Не удалось определить вид животного — проверьте поле.")

    draft["is_for_neutered"] = bool(transcription.is_for_neutered)
    draft["energy_kcal_per_100g"] = transcription.energy_kcal_per_100g
    draft["composition_text"] = _compose_label_text(transcription)

    if not draft["name"]:
        warnings.append("Название не найдено — впишите его вручную.")
    if draft["feeding_purpose"] == "unknown":
        warnings.append(
            "Не указано, полнорационный ли корм. Если на упаковке написано «полнорационный» — "
            "выберите это в поле «Роль продукта»: без этого корм не считается основой рациона."
        )
    if not transcription.nutrients:
        warnings.append("Анализ (белок, жир, клетчатка) не распознан — без него выводы будут неточными.")
    if transcription.unreadable:
        warnings.append("Не читается: " + "; ".join(transcription.unreadable))

    parsed = parse_food_label(draft["composition_text"])
    if transcription.nutrients and not parsed.nutrients:
        warnings.append("Показатели анализа распознаны, но не разобраны — проверьте их в тексте.")
    if transcription.energy_kcal_per_100g is None:
        if estimate_energy_kcal_per_100g(parsed.nutrients) is not None:
            warnings.append(
                "Калорийность не указана — при анализе посчитаем её по белку, жиру, золе, "
                "клетчатке и влаге (погрешность около 10%)."
            )
        else:
            warnings.append("Калорийность не найдена — порцию рассчитать не получится.")

    draft["warnings"] = warnings
    return draft


def _compose_label_text(transcription: LabelTranscription) -> str:
    parts = [f"Состав: {transcription.ingredients_text.strip().rstrip('.')}."]

    if transcription.additives_text:
        parts.append(f"Пищевые добавки: {transcription.additives_text.strip().rstrip('.')}.")

    if transcription.nutrients:
        values = ", ".join(
            f"{nutrient.name.strip()} {_format_number(nutrient.value)}{_format_nutrient_unit(nutrient)}"
            for nutrient in transcription.nutrients
        )
        parts.append(f"Гарантированные показатели: {values}.")

    if transcription.energy_kcal_per_100g is not None:
        parts.append(
            f"Энергетическая ценность: {_format_number(transcription.energy_kcal_per_100g)} ккал/100 г."
        )

    return "\n".join(parts)


def _nutrient_key(name: str) -> str:
    lowered = name.lower()
    for fragment, (key, _label) in NUTRIENT_NAMES.items():
        if fragment in lowered:
            return key
    return ""


def _format_number(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _format_unit(unit: str) -> str:
    unit = unit.strip()
    return unit if unit == "%" else f" {unit}"


def _format_nutrient_unit(nutrient: LabelNutrient) -> str:
    unit = nutrient.unit.strip()
    # модель иногда сохраняет кальций и фосфор из раздела «на 100 г» как
    # простые граммы. В гарантированном анализе это массовая доля: г/100 г = %
    if unit.lower() == "г" and _nutrient_key(nutrient.name) in {
        "calcium",
        "phosphorus",
    }:
        unit = "%"
    return _format_unit(unit)
