import { Stack, useLocalSearchParams, useRouter } from "expo-router";
import { Pencil, Trash } from "@/components/icons";
import { observer } from "mobx-react-lite";
import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, useWindowDimensions, View } from "react-native";

import { PetAvatar } from "@/components/pets/PetAvatar";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Eyebrow } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { confirm } from "@/lib/confirm";
import { activityNames, formatAge } from "@/lib/format";
import { petKindLabel } from "@/lib/pet-labels";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";
import { showToast } from "@/lib/toast";

export default observer(function PetScreen() {
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 920;
  const { id } = useLocalSearchParams<{ id: string }>();
  const petId = Number(id);
  const pet = petsStore.byId(petId);
  const energy = petsStore.energy.get(petId);
  const [energyError, setEnergyError] = useState("");

  useEffect(() => {
    // прямой заход по ссылке в вебе: списка ещё нет в памяти
    if (!petsStore.loaded) void petsStore.load();
  }, []);

  useEffect(() => {
    if (!pet || energy) return;
    petsStore.loadEnergy(pet.id).catch((error) => setEnergyError(errorMessage(error, "Не удалось выполнить расчёт")));
  }, [pet, energy]);

  if (!pet) {
    return <Screen>{petsStore.loaded ? <Notice tone="error">Питомец не найден.</Notice> : <ActivityIndicator color={theme.tint} />}</Screen>;
  }

  const remove = async () => {
    const ok = await confirm(`Удалить «${pet.name}»?`, "Профиль и связанная с ним история будут удалены без возможности восстановления.", "Удалить");
    if (!ok) return;
    try {
      await petsStore.remove(pet.id);
      showToast("Профиль удалён");
      router.back();
    } catch (error) {
      showToast(errorMessage(error, "Не удалось удалить профиль"));
    }
  };

  return (
    <Screen maxWidth={1080}>
      <Stack.Screen options={{ title: pet.name }} />

      <Card style={[styles.hero, !wide && styles.heroStack]}>
        <View style={[styles.decorativeCircle, styles.circleOne]} />
        <View style={[styles.decorativeCircle, styles.circleTwo]} />
        <View style={styles.avatarRing}>
          <PetAvatar uri={pet.avatar_url} species={pet.species} size={wide ? 176 : 132} />
        </View>
        <View style={[styles.header, !wide && styles.headerCentered]}>
          <Eyebrow style={styles.heroEyebrow}>{petKindLabel(pet)}</Eyebrow>
          <Display style={styles.heroTitle}>{pet.name}</Display>
          <Body style={[styles.heroBody, !wide ? styles.centeredText : undefined]}>
            {pet.breed || "Порода не указана"} · {formatAge(pet.birth_date)} · {pet.sex === "female" ? "самка" : "самец"}
          </Body>
          <Button title="Изменить профиль и фото" variant="secondary" icon={Pencil} onPress={() => router.push({ pathname: "/pet/[id]/edit", params: { id: String(pet.id) } })} style={styles.heroButton} />
        </View>
      </Card>

      <View style={[styles.columns, wide && styles.columnsWide]}>
        <Card style={styles.columnCard}>
          <Eyebrow tone="muted">Энергия в сутки</Eyebrow>
          {energy ? (
            <>
              <Display style={{ color: theme.accent }}>≈ {energy.daily_kcal} ккал</Display>
              <Body>{energy.explanation}</Body>
              <Caption>
                Энергия покоя {energy.resting_kcal} ккал × коэффициент {energy.factor}. Это ориентир: следите за весом и упитанностью.
              </Caption>
            </>
          ) : energyError ? (
            <Notice tone="error">{energyError}</Notice>
          ) : (
            <ActivityIndicator color={theme.tint} />
          )}
        </Card>

        <Card style={styles.columnCard}>
          <Row label="Вес" value={`${pet.current_weight_kg} кг`} />
          <Row label="Активность" value={activityNames[pet.activity_level]} />
          <Row label={pet.sex === "male" ? "Кастрация" : "Стерилизация"} value={pet.is_neutered ? "да" : "нет"} />
          <Row label="Аллергии" value={pet.allergies.map((a) => a.name).join(", ") || "не указаны"} />
          <Row label="Особенности здоровья" value={pet.conditions.map((c) => c.name).join(", ") || "не указаны"} />
          {pet.notes ? <Row label="Заметки" value={pet.notes} /> : null}
        </Card>
      </View>

      <View style={styles.actions}>
        <Button title="Удалить профиль" variant="destructive" icon={Trash} onPress={remove} style={styles.deleteButton} />
      </View>
    </Screen>
  );
});

function Row({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.row}>
      <Caption>{label}</Caption>
      <Emphasis style={styles.rowValue}>{value}</Emphasis>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { gap: space.sm },
  headerCentered: { alignItems: "center" },
  centeredText: { textAlign: "center" },
  hero: { minHeight: 290, flexDirection: "row", alignItems: "center", padding: space.xxxl, gap: space.xxxl, overflow: "hidden", backgroundColor: "#080B32", borderColor: "#080B32" },
  heroStack: { flexDirection: "column", padding: space.xl },
  avatarRing: { padding: 7, borderRadius: 999, backgroundColor: "#ECAAC5", zIndex: 1 },
  heroEyebrow: { color: "#ECAAC5" },
  heroTitle: { color: "#FFFDFC" },
  heroBody: { color: "#D8D5DF" },
  heroButton: { alignSelf: "flex-start", marginTop: space.sm },
  decorativeCircle: { position: "absolute", borderRadius: 999, backgroundColor: "rgba(236,170,197,0.13)" },
  circleOne: { width: 250, height: 250, left: -90, bottom: -120 },
  circleTwo: { width: 190, height: 190, right: -45, top: -80 },
  columns: { gap: space.xl },
  columnsWide: { flexDirection: "row", alignItems: "stretch" },
  columnCard: { flex: 1 },
  row: { gap: 2 },
  rowValue: { fontSize: 16 },
  actions: { flexDirection: "row", gap: space.md },
  deleteButton: { alignSelf: "flex-start", minHeight: 40, paddingVertical: space.sm, paddingHorizontal: space.lg },
});
