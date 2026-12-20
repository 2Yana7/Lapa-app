import { useState } from "react";
import { StyleSheet, View } from "react-native";

import { ImagePlus } from "@/components/icons";
import { AvatarEditor } from "@/components/pets/AvatarEditor";
import { PetAvatar } from "@/components/pets/PetAvatar";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { DateField } from "@/components/ui/DateField";
import { Notice } from "@/components/ui/Notice";
import { Body, Caption, Emphasis } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { Toggle } from "@/components/ui/Toggle";
import { space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { pickPetAvatar, type PetAvatarUpload } from "@/lib/pet-avatar";
import type { Pet, PetDraft } from "@/lib/types";

export const emptyPet: PetDraft = {
  name: "",
  species: "cat",
  breed: "",
  birth_date: "",
  sex: "female",
  current_weight_kg: "",
  activity_level: "normal",
  is_neutered: false,
  notes: "",
  allergies_input: [],
  conditions_input: [],
};

export function draftFromPet(pet: Pet): PetDraft {
  return {
    name: pet.name,
    species: pet.species,
    breed: pet.breed,
    birth_date: pet.birth_date,
    sex: pet.sex,
    current_weight_kg: pet.current_weight_kg,
    activity_level: pet.activity_level,
    is_neutered: pet.is_neutered,
    notes: pet.notes,
    allergies_input: pet.allergies.map((allergy) => allergy.name),
    conditions_input: pet.conditions.map((condition) => condition.name),
  };
}

type Props = {
  initial: PetDraft;
  initialAvatarUrl?: string | null;
  submitLabel: string;
  onSubmit: (draft: PetDraft, avatar: PetAvatarUpload | null) => Promise<void>;
};

export function PetForm({ initial, initialAvatarUrl, submitLabel, onSubmit }: Props) {
  const [draft, setDraft] = useState(initial);
  // списки редактируются строкой через запятую — так быстрее, чем чипами
  const [allergies, setAllergies] = useState(initial.allergies_input.join(", "));
  const [conditions, setConditions] = useState(initial.conditions_input.join(", "));
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [avatar, setAvatar] = useState<PetAvatarUpload | null>(null);
  const [avatarToEdit, setAvatarToEdit] = useState<PetAvatarUpload | null>(null);

  const update = <K extends keyof PetDraft>(key: K, value: PetDraft[K]) => setDraft((current) => ({ ...current, [key]: value }));
  const canSubmit = draft.name.trim() && draft.birth_date && Number(draft.current_weight_kg.replace(",", ".")) > 0;

  const chooseAvatar = async () => {
    try {
      setError("");
      const selected = await pickPetAvatar();
      if (selected) setAvatarToEdit(selected);
    } catch (requestError) {
      setError(errorMessage(requestError, "Не удалось открыть фотографию"));
    }
  };

  const submit = async () => {
    setError("");
    setSaving(true);
    try {
      await onSubmit(
        {
          ...draft,
          name: draft.name.trim(),
          breed: draft.breed.trim(),
          current_weight_kg: draft.current_weight_kg.replace(",", "."),
          allergies_input: splitList(allergies),
          conditions_input: splitList(conditions),
        },
        avatar,
      );
    } catch (requestError) {
      setError(errorMessage(requestError, "Не удалось сохранить питомца"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={styles.form}>
      {avatarToEdit ? (
        <AvatarEditor
          avatar={avatarToEdit}
          onCancel={() => setAvatarToEdit(null)}
          onConfirm={(edited) => {
            setAvatar(edited);
            setAvatarToEdit(null);
          }}
        />
      ) : null}
      <Card style={styles.photoCard}>
        <PetAvatar uri={avatar?.uri ?? initialAvatarUrl} species={draft.species} size={96} />
        <View style={styles.photoCopy}>
          <Emphasis>Фотография питомца</Emphasis>
          <Body tone="muted">После выбора можно повернуть и приблизить снимок.</Body>
          <Button title={avatar || initialAvatarUrl ? "Заменить фото" : "Добавить фото"} variant="secondary" icon={ImagePlus} onPress={chooseAvatar} style={styles.photoButton} />
        </View>
      </Card>

      <Card>
        <TextField label="Кличка" value={draft.name} onChangeText={(v) => update("name", v)} />
        <Choice
          label="Вид"
          value={draft.species}
          onChange={(v) => update("species", v)}
          options={[
            { value: "cat", label: draft.sex === "male" ? "Кот" : "Кошка" },
            { value: "dog", label: draft.sex === "male" ? "Пёс" : "Собака" },
          ]}
        />
        <TextField label="Порода" value={draft.breed} onChangeText={(v) => update("breed", v)} />
        <DateField label="Дата рождения" value={draft.birth_date} onChange={(v) => update("birth_date", v)} maximumDate={new Date()} />
        <Choice
          label="Пол"
          value={draft.sex}
          onChange={(v) => update("sex", v)}
          options={[
            { value: "female", label: "Самка" },
            { value: "male", label: "Самец" },
          ]}
        />
      </Card>

      <Card>
        <TextField
          label="Текущий вес, кг"
          value={draft.current_weight_kg}
          onChangeText={(v) => update("current_weight_kg", v)}
          keyboardType="decimal-pad"
          placeholder="Например, 4.2"
        />
        <Choice
          label="Активность"
          value={draft.activity_level}
          onChange={(v) => update("activity_level", v)}
          options={[
            { value: "low", label: "Низкая" },
            { value: "normal", label: "Средняя" },
            { value: "high", label: "Высокая" },
          ]}
        />
        <Toggle label={draft.sex === "male" ? "Кастрирован" : "Стерилизована"} value={draft.is_neutered} onChange={(v) => update("is_neutered", v)} />
      </Card>

      <Card>
        <TextField label="Аллергии" value={allergies} onChangeText={setAllergies} placeholder="Например: курица, пшеница" hint="Через запятую" />
        <TextField label="Хронические особенности" value={conditions} onChangeText={setConditions} placeholder="Например: МКБ, артрит" hint="Через запятую" />
        <TextField label="Заметки" value={draft.notes} onChangeText={(v) => update("notes", v)} multiline style={styles.notes} />
      </Card>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {!canSubmit && <Caption>Заполните кличку, дату рождения и вес.</Caption>}
      <Button title={submitLabel} loading={saving} disabled={!canSubmit} onPress={submit} />
    </View>
  );
}

function splitList(value: string) {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

const styles = StyleSheet.create({
  form: { gap: space.xl },
  photoCard: { flexDirection: "row", alignItems: "center", gap: space.xl },
  photoCopy: { flex: 1, gap: space.sm },
  photoButton: { alignSelf: "flex-start" },
  notes: { minHeight: 90 },
});
