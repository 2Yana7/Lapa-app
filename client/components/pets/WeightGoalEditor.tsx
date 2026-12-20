import { useState } from "react";
import { StyleSheet, View } from "react-native";

import { Button } from "@/components/ui/Button";
import { Choice } from "@/components/ui/Choice";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Caption } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { petsStore } from "@/lib/stores/rootStore";
import type { Pet, WeightGoal } from "@/lib/types";

export function WeightGoalEditor({ pet, subtitle }: { pet: Pet; subtitle?: string }) {
  const hasRange = !!pet.weight_goal_min_kg && pet.weight_goal_min_kg !== pet.weight_goal_max_kg;
  const [mode, setMode] = useState<"target" | "range">(hasRange ? "range" : "target");
  const [minimum, setMinimum] = useState(pet.weight_goal_min_kg ?? "");
  const [maximum, setMaximum] = useState(pet.weight_goal_max_kg ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");

  async function persist(goal: WeightGoal) {
    setSaving(true);
    setError("");
    setSaved("");
    try {
      await petsStore.saveWeightGoal(pet.id, goal);
      setMinimum(goal.weight_goal_min_kg ?? "");
      setMaximum(goal.weight_goal_max_kg ?? "");
      setSaved(goal.weight_goal_min_kg ? "Цель сохранена" : "Цель убрана");
    } catch (failure) {
      setError(errorMessage(failure, "Не удалось сохранить цель"));
    } finally {
      setSaving(false);
    }
  }

  function save() {
    const lower = minimum.trim().replace(",", ".");
    const upper = mode === "range" ? maximum.trim().replace(",", ".") : lower;
    setSaved("");
    if (![lower, upper].every((value) => /^\d{1,4}(?:\.\d{1,2})?$/.test(value) && Number(value) > 0)) {
      setError(mode === "range" ? "Введите обе границы диапазона, например 4,2 и 4,5." : "Введите целевой вес, например 4,2.");
      return;
    }
    if (mode === "range" && Number(lower) >= Number(upper)) {
      setError("Минимальный вес должен быть меньше максимального.");
      return;
    }
    void persist({ weight_goal_min_kg: lower, weight_goal_max_kg: upper });
  }

  return (
    <Collapsible title="Цель по весу" subtitle={subtitle ?? "По желанию · задать цель"}>
      <Caption>
        {pet.weight_goal_start_kg ? "Стартовый вес" : "Вес из профиля на старте"}: {Number(pet.weight_goal_start_kg ?? pet.current_weight_kg).toLocaleString("ru-RU")} кг
      </Caption>
      <Choice
        label="Вид цели"
        value={mode}
        options={[{ value: "target", label: "Один вес" }, { value: "range", label: "Диапазон" }]}
        onChange={(value) => {
          if (saving) return;
          setMode(value);
          setError("");
        }}
      />
      <TextField label={mode === "target" ? "Целевой вес, кг" : "Минимальный вес, кг"} placeholder="Например, 4,2" value={minimum} onChangeText={setMinimum} keyboardType="decimal-pad" editable={!saving} />
      {mode === "range" ? (
        <TextField label="Максимальный вес, кг" placeholder="Например, 4,5" value={maximum} onChangeText={setMaximum} keyboardType="decimal-pad" editable={!saving} />
      ) : null}
      {error ? <Notice tone="error">{error}</Notice> : null}
      {saved ? <Caption accessibilityLiveRegion="polite">{saved}</Caption> : null}
      <View style={styles.actions}>
        <Button title="Сохранить цель" variant="secondary" loading={saving} onPress={save} />
        {subtitle ? (
          <Button title="Убрать цель" variant="plain" disabled={saving} onPress={() => void persist({
            weight_goal_min_kg: null,
            weight_goal_max_kg: null,
          })} />
        ) : null}
      </View>
    </Collapsible>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
});
