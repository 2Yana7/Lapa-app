import csv
from datetime import datetime, timezone
from pathlib import Path

import joblib
from django.conf import settings
from django.core.management.base import BaseCommand
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


class Command(BaseCommand):
    help = "Обучает TF-IDF-классификатор категорий ингредиентов."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dataset",
            type=Path,
            default=settings.BASE_DIR / "data" / "ingredients.csv",
        )
        parser.add_argument(
            "--output",
            type=Path,
            default=settings.BASE_DIR / "models" / "ingredient_classifier.joblib",
        )

    def handle(self, *args, **options):
        ingredients, categories = self._read_dataset(options["dataset"])
        ingredients, categories = self._augment_samples(ingredients, categories)
        train_x, test_x, train_y, test_y = train_test_split(
            ingredients,
            categories,
            test_size=0.25,
            random_state=42,
            stratify=categories,
        )

        pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(2, 5),
                        min_df=1,
                    ),
                ),
                (
                    "classifier",
                    LogisticRegression(
                        max_iter=1500,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        )
        pipeline.fit(train_x, train_y)

        predictions = pipeline.predict(test_x)
        report = classification_report(test_y, predictions, zero_division=0)
        version = datetime.now(timezone.utc).strftime("tfidf-%Y%m%d-%H%M%S")

        output_path = options["output"]
        output_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "pipeline": pipeline,
                "version": version,
                "classification_report": report,
            },
            output_path,
        )

        self.stdout.write(report)
        self.stdout.write(self.style.SUCCESS(f"Модель {version} сохранена: {output_path}"))

    @staticmethod
    def _read_dataset(path: Path) -> tuple[list[str], list[str]]:
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = list(csv.DictReader(source))

        ingredients = [row["ingredient"].strip().lower() for row in rows]
        categories = [row["category"].strip() for row in rows]
        return ingredients, categories

    @staticmethod
    def _augment_samples(
        ingredients: list[str],
        categories: list[str],
    ) -> tuple[list[str], list[str]]:
        templates = (
            "{}",
            "сушеный {}",
            "натуральный {}",
            "дегидрированный {}",
            "{} кормового качества",
        )
        augmented_ingredients = []
        augmented_categories = []

        for ingredient, category in zip(ingredients, categories, strict=True):
            for template in templates:
                augmented_ingredients.append(template.format(ingredient))
                augmented_categories.append(category)

        return augmented_ingredients, augmented_categories

