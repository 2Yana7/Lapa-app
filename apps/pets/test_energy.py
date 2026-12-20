from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Pet
from .services.energy import estimate_daily_energy


class EnergyEstimateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user("energy-owner")

    def test_neutered_adult_cat_uses_expected_factor(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Луна",
            species=Pet.Species.CAT,
            birth_date=date(2022, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg=Decimal("4.00"),
            activity_level=Pet.ActivityLevel.NORMAL,
            is_neutered=True,
        )

        estimate = estimate_daily_energy(pet, today=date(2026, 10, 17))

        self.assertEqual(estimate.resting_kcal, 198)
        self.assertEqual(estimate.daily_kcal, 238)
        self.assertEqual(estimate.factor, Decimal("1.2"))

    def test_young_dog_uses_growth_factor(self):
        pet = Pet.objects.create(
            owner=self.owner,
            name="Рэй",
            species=Pet.Species.DOG,
            birth_date=date(2026, 8, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg=Decimal("5.00"),
            activity_level=Pet.ActivityLevel.NORMAL,
        )

        estimate = estimate_daily_energy(pet, today=date(2026, 10, 17))

        self.assertEqual(estimate.factor, Decimal("3.0"))

