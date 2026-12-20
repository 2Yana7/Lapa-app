from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class Food(TimeStampedModel):
    class TargetSpecies(models.TextChoices):
        CAT = "cat", "Кошки"
        DOG = "dog", "Собаки"

    class LifeStage(models.TextChoices):
        ALL = "all", "Для всех возрастов"
        JUNIOR = "junior", "Для растущих животных"
        ADULT = "adult", "Для взрослых животных"
        SENIOR = "senior", "Для пожилых животных"

    class TargetSize(models.TextChoices):
        ANY = "any", "Любой размер"
        SMALL = "small", "Мелкие породы"
        MEDIUM = "medium", "Средние породы"
        LARGE = "large", "Крупные породы"

    class DietaryProfile(models.TextChoices):
        STANDARD = "standard", "Стандартный рацион"
        WEIGHT_CONTROL = "weight_control", "Контроль веса"
        HYPOALLERGENIC = "hypoallergenic", "Гипоаллергенный"
        SENSITIVE_DIGESTION = "sensitive_digestion", "Чувствительное пищеварение"
        URINARY = "urinary", "Поддержка мочевыделительной системы"
        RENAL = "renal", "Специализированный почечный рацион"
        JOINT_SUPPORT = "joint_support", "Поддержка суставов и подвижности"
        SKIN_COAT = "skin_coat", "Поддержка кожи и шерсти"
        HAIRBALL = "hairball", "Контроль образования комков шерсти"
        DENTAL = "dental", "Поддержка здоровья полости рта"
        CARDIAC = "cardiac", "Поддержка сердечно-сосудистой системы"
        DIABETIC = "diabetic", "Контроль уровня глюкозы"
        HEPATIC = "hepatic", "Поддержка функции печени"

    class FeedingPurpose(models.TextChoices):
        UNKNOWN = "unknown", "Не указано"
        COMPLETE = "complete", "Полнорационный корм"
        COMPLEMENTARY = "complementary", "Дополнительный корм"
        TREAT = "treat", "Лакомство"

    class FoodForm(models.TextChoices):
        UNKNOWN = "unknown", "Не указано"
        DRY = "dry", "Сухой"
        WET = "wet", "Влажный"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="foods",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    brand = models.CharField(max_length=150, blank=True)
    is_favorite = models.BooleanField(default=False)
    target_species = models.CharField(max_length=10, choices=TargetSpecies.choices)
    composition_text = models.TextField()
    life_stage = models.CharField(
        max_length=10,
        choices=LifeStage.choices,
        default=LifeStage.ALL,
    )
    is_for_neutered = models.BooleanField(default=False)
    target_size = models.CharField(
        max_length=10,
        choices=TargetSize.choices,
        default=TargetSize.ANY,
    )
    dietary_profile = models.CharField(
        max_length=30,
        choices=DietaryProfile.choices,
        default=DietaryProfile.STANDARD,
    )
    additives_text = models.TextField(blank=True)
    declared_nutrients = models.JSONField(default=dict, blank=True)
    feeding_purpose = models.CharField(
        max_length=20,
        choices=FeedingPurpose.choices,
        default=FeedingPurpose.UNKNOWN,
    )
    food_form = models.CharField(
        max_length=10,
        choices=FoodForm.choices,
        default=FoodForm.UNKNOWN,
    )
    energy_kcal_per_100g = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True
    )
    # калорийность посчитана по анализу (services/energy_estimate.py), а не взята с упаковки
    energy_is_estimated = models.BooleanField(default=False)
    source_url = models.URLField(max_length=1000, blank=True)
    source_title = models.CharField(max_length=300, blank=True)
    source_retrieved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.brand} {self.name}".strip()


class FeedingPlan(TimeStampedModel):
    pet = models.OneToOneField("pets.Pet", on_delete=models.CASCADE, related_name="feeding_plan")
    # снимки продуктов сохраняют рацион, даже если корм удалён из истории анализа
    items = models.JSONField(default=list)
    feeding_times = models.JSONField(default=list)
    reminders_enabled = models.BooleanField(default=False)


class Ingredient(TimeStampedModel):
    class Category(models.TextChoices):
        ANIMAL_PROTEIN = "animal_protein", "Животный белок"
        PLANT_PROTEIN = "plant_protein", "Растительный белок"
        GRAIN = "grain", "Зерновой компонент"
        FAT = "fat", "Жир"
        FIBER = "fiber", "Клетчатка"
        CARBOHYDRATE = "carbohydrate", "Углеводный компонент"
        VITAMIN_MINERAL = "vitamin_mineral", "Витаминно-минеральная добавка"
        ADDITIVE = "additive", "Технологическая добавка"
        OTHER = "other", "Другое"

    food = models.ForeignKey(Food, on_delete=models.CASCADE, related_name="ingredients")
    raw_name = models.CharField(max_length=250)
    normalized_name = models.CharField(max_length=250)
    position = models.PositiveIntegerField()
    predicted_category = models.CharField(max_length=30, choices=Category.choices)
    confidence = models.FloatField(null=True, blank=True)
    model_version = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["food", "position"], name="unique_food_position")
        ]



class LabelReadCache(TimeStampedModel):
    """Результат распознавания фото или карточки магазина.

    Ключ — хеш байтов фото или адрес страницы. Состав корма не личные данные,
    поэтому кеш общий для всех пользователей: одна и та же пачка или ссылка
    не уходит в нейросеть повторно.
    """

    class Kind(models.TextChoices):
        PHOTO = "photo", "Фото этикетки"
        PAGE = "page", "Страница магазина"

    key = models.CharField(max_length=128, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    source = models.CharField(max_length=100)
    result = models.JSONField()
