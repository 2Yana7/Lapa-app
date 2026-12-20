type PetIdentity = { species: "cat" | "dog"; sex: "male" | "female" };

export function petKindLabel(pet: PetIdentity) {
  if (pet.species === "cat") return pet.sex === "male" ? "Кот" : "Кошка";
  return pet.sex === "male" ? "Пёс" : "Собака";
}

export function neuteredStatusLabel(pet: { sex: PetIdentity["sex"]; is_neutered: boolean }) {
  if (pet.sex === "male") return pet.is_neutered ? "Кастрирован" : "Не кастрирован";
  return pet.is_neutered ? "Стерилизована" : "Не стерилизована";
}
