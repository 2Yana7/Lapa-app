from dataclasses import dataclass

from apps.pets.models import Pet


@dataclass(frozen=True)
class BreedProfile:
    size: str
    senior_age_years: int


DOG_BREEDS = {
    "чихуахуа": BreedProfile("small", 10),
    "йоркширский терьер": BreedProfile("small", 10),
    "шпиц": BreedProfile("small", 10),
    "мопс": BreedProfile("small", 9),
    "такса": BreedProfile("small", 9),
    "джек-рассел-терьер": BreedProfile("small", 9),
    "бигль": BreedProfile("medium", 8),
    "бордер-колли": BreedProfile("medium", 8),
    "кокер-спаниель": BreedProfile("medium", 8),
    "сиба-ину": BreedProfile("medium", 9),
    "хаски": BreedProfile("medium", 8),
    "лабрадор": BreedProfile("large", 7),
    "золотистый ретривер": BreedProfile("large", 7),
    "немецкая овчарка": BreedProfile("large", 7),
    "доберман": BreedProfile("large", 7),
    "ротвейлер": BreedProfile("large", 7),
    "алабай": BreedProfile("large", 6),
    "сенбернар": BreedProfile("large", 6),
    "немецкий дог": BreedProfile("large", 6),
}


def get_breed_profile(pet: Pet) -> BreedProfile:
    if pet.species == Pet.Species.CAT:
        return BreedProfile("any", 10)

    normalized_breed = pet.breed.strip().lower()

    for breed_name, profile in DOG_BREEDS.items():
        if breed_name in normalized_breed:
            return profile

    weight = float(pet.current_weight_kg)
    if weight < 10:
        return BreedProfile("small", 10)
    if weight < 25:
        return BreedProfile("medium", 8)
    return BreedProfile("large", 7)

