from dataclasses import dataclass
from pathlib import Path
import re

import joblib


@dataclass(frozen=True)
class Classification:
    category: str
    confidence: float




KNOWN_INGREDIENT_RULES = (
    (
        re.compile(
            r"(?:загустител|красител|бета[-\s]?каротин|консервант|антиокислител|"
            r"антиоксидант|ароматизатор|стабилизатор|эмульгатор|глицерол)",
            re.IGNORECASE,
        ),
        "additive",
    ),
    (
        re.compile(r"(?:^|\s)(?:сахар(?:а|ы)?|декстроз|глюкозный\s+сироп)(?:$|\s)", re.IGNORECASE),
        "carbohydrate",
    ),
    (
        re.compile(
            r"(?:свекловичн(?:ый|ого)\s+жом|растительн(?:ая|ой)\s+клетчатк|"
            r"целлюлоз|инулин|подорожник|фруктоолигосахарид|маннан.*олигосахарид)",
            re.IGNORECASE,
        ),
        "fiber",
    ),
    (
        re.compile(r"(?:витамин|минеральн(?:ые|ая)\s+веществ|микроэлемент)", re.IGNORECASE),
        "vitamin_mineral",
    ),
)


def classify_known_ingredient(ingredient: str) -> Classification | None:
    """Вернуть точную категорию для терминов с однозначным значением."""
    normalized = " ".join(ingredient.lower().split())
    padded = f" {normalized} "
    for pattern, category in KNOWN_INGREDIENT_RULES:
        if pattern.search(padded):
            return Classification(category=category, confidence=1.0)
    return None


class IngredientClassifier:
    def __init__(self, model_path: Path):
        if not model_path.exists():
            raise FileNotFoundError(
                "Модель ингредиентов не обучена. Выполните train_ingredient_model."
            )

        payload = joblib.load(model_path)
        self.pipeline = payload["pipeline"]
        self.version = payload["version"]

    def classify(self, ingredient: str) -> Classification:
        known = classify_known_ingredient(ingredient)
        if known is not None:
            return known

        probabilities = self.pipeline.predict_proba([ingredient])[0]
        best_index = probabilities.argmax()
        confidence = round(float(probabilities[best_index]), 4)

        # низкая вероятность означает, что обучающая выборка не содержит
        # достаточно похожих примеров. В таком случае честнее показать
        # неопределённость, чем уверенно присвоить неверную категорию
        if confidence < 0.45:
            return Classification(category="other", confidence=confidence)

        return Classification(
            category=self.pipeline.classes_[best_index],
            confidence=confidence,
        )

