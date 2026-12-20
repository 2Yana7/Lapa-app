import { makeAutoObservable, runInAction } from "mobx";

import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { avatarFormData, type PetAvatarUpload } from "@/lib/pet-avatar";
import type { EnergyEstimate, Pet, PetDraft, WeightGoal } from "@/lib/types";

export class PetsStore {
  pets: Pet[] = [];
  loaded = false;
  error = "";
  private loadVersion = 0;
  energy = new Map<number, EnergyEstimate>();

  constructor() {
    makeAutoObservable(this);
  }

  byId(id: number) {
    return this.pets.find((pet) => pet.id === id);
  }

  async load() {
    const version = ++this.loadVersion;
    try {
      const pets = await api.pets();
      if (version !== this.loadVersion) return;
      runInAction(() => {
        for (const pet of pets) {
          const previous = this.byId(pet.id);
          if (previous && previous.current_weight_kg !== pet.current_weight_kg) this.energy.delete(pet.id);
        }
        this.pets = pets;
        this.loaded = true;
        this.error = "";
      });
    } catch (error) {
      if (version !== this.loadVersion) return;
      runInAction(() => {
        this.error = errorMessage(error, "Не удалось загрузить питомцев");
      });
    }
  }

  async save(draft: PetDraft, petId?: number) {
    const pet = petId ? await api.updatePet(petId, draft) : await api.createPet(draft);
    runInAction(() => {
      this.pets = petId ? this.pets.map((current) => (current.id === pet.id ? pet : current)) : [...this.pets, pet];
      // вес и активность могли измениться — старый расчёт энергии неверен
      this.energy.delete(pet.id);
    });
    return pet;
  }

  async remove(petId: number) {
    await api.deletePet(petId);
    runInAction(() => {
      this.pets = this.pets.filter((pet) => pet.id !== petId);
      this.energy.delete(petId);
    });
  }

  async uploadAvatar(petId: number, avatar: PetAvatarUpload) {
    const pet = await api.uploadPetAvatar(petId, await avatarFormData(avatar));
    runInAction(() => {
      this.pets = this.pets.map((current) => (current.id === pet.id ? pet : current));
    });
    return pet;
  }

  async loadEnergy(petId: number) {
    const estimate = await api.energy(petId);
    runInAction(() => this.energy.set(petId, estimate));
    return estimate;
  }

  async saveWeightGoal(petId: number, goal: WeightGoal) {
    const saved = await api.saveWeightGoal(petId, goal);
    runInAction(() => {
      this.pets = this.pets.map((pet) => (pet.id === petId ? { ...pet, ...saved } : pet));
    });
  }

  reset() {
    this.loadVersion++;
    this.pets = [];
    this.loaded = false;
    this.error = "";
    this.energy.clear();
  }
}
