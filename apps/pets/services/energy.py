from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal

from apps.pets.models import Pet


@dataclass(frozen=True)
class EnergyEstimate:
    resting_kcal: int
    daily_kcal: int
    factor: Decimal
    explanation: str

    def as_dict(self):
        result = asdict(self)
        result["factor"] = float(self.factor)
        return result


def estimate_daily_energy(pet: Pet, today: date | None = None) -> EnergyEstimate:
    calculation_date = today or date.today()
    age_months = _age_in_months(pet.birth_date, calculation_date)
    weight = float(pet.current_weight_kg)
    resting_energy = 70 * weight**0.75
    factor, explanation = _energy_factor(pet, age_months)

    return EnergyEstimate(
        resting_kcal=round(resting_energy),
        daily_kcal=round(resting_energy * float(factor)),
        factor=factor,
        explanation=explanation,
    )


def _age_in_months(birth_date: date, current_date: date) -> int:
    months = (current_date.year - birth_date.year) * 12
    months += current_date.month - birth_date.month

    if current_date.day < birth_date.day:
        months -= 1

    return max(months, 0)


def _energy_factor(pet: Pet, age_months: int) -> tuple[Decimal, str]:
    if pet.species == Pet.Species.DOG:
        if age_months < 4:
            return Decimal("3.0"), "Щенок младше четырёх месяцев"
        if age_months < 12:
            return Decimal("2.0"), "Растущая собака младше одного года"

        factors = {
            Pet.ActivityLevel.LOW: Decimal("1.2"),
            Pet.ActivityLevel.NORMAL: Decimal("1.6") if pet.is_neutered else Decimal("1.8"),
            Pet.ActivityLevel.HIGH: Decimal("2.0"),
        }
        return factors[pet.activity_level], "Взрослая собака с учётом активности и стерилизации"

    if age_months < 12:
        return Decimal("2.5"), "Котёнок младше одного года"

    factors = {
        Pet.ActivityLevel.LOW: Decimal("1.0"),
        Pet.ActivityLevel.NORMAL: Decimal("1.2") if pet.is_neutered else Decimal("1.4"),
        Pet.ActivityLevel.HIGH: Decimal("1.4"),
    }
    return factors[pet.activity_level], "Взрослая кошка с учётом активности и стерилизации"

