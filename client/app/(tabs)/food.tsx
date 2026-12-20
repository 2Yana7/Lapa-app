import { useLocalSearchParams, useRouter } from "expo-router";
import { Link2, Search } from "@/components/icons";
import { observer } from "mobx-react-lite";
import { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, useWindowDimensions, View } from "react-native";

import { AnalysisSummaryPanel } from "@/components/food/AnalysisSummaryPanel";
import {
  dietaryProfileOptions,
  emptyFood,
  feedingPurposeOptions,
  foodFormOptions,
  lifeStageOptions,
  targetSizeOptions,
} from "@/components/food/foodOptions";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Eyebrow } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { Toggle } from "@/components/ui/Toggle";
import { space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { speciesName } from "@/lib/format";
import { petKindLabel } from "@/lib/pet-labels";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";
import type { AnalysisDetail, FoodDraft, FoodImportResult } from "@/lib/types";

export default observer(function FoodScreen() {
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 1180;
  const params = useLocalSearchParams<{ pet?: string }>();
  const { pets } = petsStore;
  const [petId, setPetId] = useState<number | null>(null);
  const [draft, setDraft] = useState<FoodDraft>(emptyFood);
  const [sourceUrl, setSourceUrl] = useState("");
  const [importing, setImporting] = useState(false);
  const [notice, setNotice] = useState("");
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);

  useEffect(() => {
    if (!petsStore.loaded) void petsStore.load();
  }, []);

  // единственный питомец выбирается автоматически; без питомца корм
  // оценивается только по данным этикетки
  useEffect(() => {
    const requested = Number(params.pet);
    const initial = pets.find((pet) => pet.id === requested) ?? (pets.length === 1 ? pets[0] : undefined);
    if (initial) selectPet(initial.id);
  }, [params.pet, pets.length]); // selectPet меняется каждый рендер, но читает те же pets

  const selectedPet = pets.find((pet) => pet.id === petId);
  const update = <K extends keyof FoodDraft>(key: K, value: FoodDraft[K]) => setDraft((current) => ({ ...current, [key]: value }));

  function selectPet(id: number | null) {
    setPetId(id);
  }

  // импорт по ссылке заполняет редактируемый черновик. Перед анализом
  // пользователь может сверить и дополнить данные с упаковки вручную
  const applyImported = (imported: FoodImportResult, message: string) => {
    setDraft({
      ...emptyFood,
      name: imported.name,
      brand: imported.brand,
      source_url: imported.source_url,
      source_title: imported.source_title,
      composition_text: imported.composition_text,
      // вид корма берём только с упаковки/страницы товара. Выбранный питомец
      // нужен для сравнения и не должен переписывать сведения о продукте
      target_species: imported.target_species,
      life_stage: imported.life_stage,
      dietary_profile: imported.dietary_profile,
      feeding_purpose: imported.feeding_purpose,
      food_form: imported.food_form,
      is_for_neutered: imported.is_for_neutered,
      energy_kcal_per_100g: imported.energy_kcal_per_100g?.toString() ?? null,
    });
    setAnalysis(null);
    setWarnings(imported.warnings);
    setNotice(message);
  };

  const importFromUrl = async () => {
    const requestedUrl = sourceUrl.trim();
    setError("");
    setNotice("");
    setWarnings([]);
    // новая ссылка означает новый корм. Сразу убираем сведения и результат
    // предыдущего, чтобы при неудачном распознавании их нельзя было принять
    // за данные новой карточки
    setDraft({ ...emptyFood, source_url: requestedUrl });
    setAnalysis(null);
    setImporting(true);
    try {
      const imported = await api.importFoodUrl(requestedUrl);
      setSourceUrl(imported.source_url);
      applyImported(
        imported,
        imported.composition_text ? "Данные загружены. Проверьте поля перед анализом." : "",
      );
    } catch (importError) {
      setError(errorMessage(importError, "Не удалось прочитать страницу корма"));
    } finally {
      setImporting(false);
    }
  };

  const analyze = async () => {
    setError("");
    setAnalyzing(true);
    try {
      const created = await api.createFood(draft);
      const recommendation = await api.analyzeFood(created.id, selectedPet?.id ?? null);
      const detail = await api.analysis(recommendation.id);
      setAnalysis(detail);
      if (!wide) router.push({ pathname: "/analysis/[id]", params: { id: String(recommendation.id) } });
    } catch (analyzeError) {
      setError(errorMessage(analyzeError, "Не удалось выполнить анализ"));
    } finally {
      setAnalyzing(false);
    }
  };

  const canAnalyze = Boolean(draft.name.trim() && draft.composition_text.trim());

  return (
    <Screen safeTop maxWidth={1440}>
      <View style={styles.header}>
        <Eyebrow>Питание питомца</Eyebrow>
        <Display>Анализ корма</Display>
        <Body tone="muted">Проверьте состав и назначение корма перед выбором.</Body>
      </View>

      <View style={[styles.workspace, wide && styles.workspaceWide]}>
        <View style={styles.formColumn}>
      <Card>
        <Emphasis>Для какого питомца проверяем корм</Emphasis>
        {!petsStore.loaded ? (
          <ActivityIndicator color={theme.tint} style={styles.self} />
        ) : (
          <Choice
            value={petId ? String(petId) : "none"}
            onChange={(value) => selectPet(value === "none" ? null : Number(value))}
            options={[
              { value: "none", label: "Без питомца" },
              ...pets.map((pet) => ({ value: String(pet.id), label: `${pet.name} · ${petKindLabel(pet).toLowerCase()}` })),
            ]}
          />
        )}
        <Choice
          label="Для какого вида корм (по упаковке)"
          value={draft.target_species}
          onChange={(value) => update("target_species", value)}
          options={[
            { value: "cat", label: "Кошек" },
            { value: "dog", label: "Собак" },
          ]}
        />
        {selectedPet && selectedPet.species !== draft.target_species ? (
          <Notice tone="error">
            {`Несовпадение вида: корм отмечен как продукт для ${
              draft.target_species === "cat" ? "кошек" : "собак"
            }, а ${selectedPet.name} — ${
              selectedPet.species === "cat" ? "кошка" : "собака"
            }. Такой корм будет признан неподходящим.`}
          </Notice>
        ) : null}
      </Card>

      <Card>
        <View style={styles.inline}>
          <Link2 size={18} color={theme.accent} />
          <Emphasis>Или по ссылке на товар</Emphasis>
        </View>
        <TextField value={sourceUrl} onChangeText={setSourceUrl} placeholder="https://магазин.ru/корм" keyboardType="url" autoCapitalize="none" accessibilityLabel="Ссылка на страницу корма" />
        <Button title="Загрузить" variant="secondary" loading={importing} disabled={!sourceUrl.trim()} onPress={importFromUrl} style={styles.self} />
      </Card>

      {notice ? <Notice>{notice}</Notice> : null}
      {warnings.length > 0 && <Notice tone="warning">{warnings}</Notice>}

      <Card>
        <TextField label="Название корма" value={draft.name} onChangeText={(v) => update("name", v)} />
        <TextField label="Производитель" value={draft.brand} onChangeText={(v) => update("brand", v)} />
        <TextField
          label="Состав и показатели"
          value={draft.composition_text}
          onChangeText={(v) => update("composition_text", v)}
          multiline
          placeholder="Ингредиенты, добавки и аналитические показатели с упаковки"
          hint="Можно взять с сайта производителя или магазина, а затем сверить с упаковкой."
        />
        {/* вынесено из «Дополнительных сведений»: от этого поля зависит, считается ли
            корм основой рациона, а магазины часто его не указывают */}
        <Choice label="Роль продукта" value={draft.feeding_purpose} options={feedingPurposeOptions} onChange={(v) => update("feeding_purpose", v)} />
        {draft.feeding_purpose === "unknown" && (
          <Caption>Если на упаковке написано «полнорационный» — выберите это: иначе корм не засчитывается как основа рациона.</Caption>
        )}
      </Card>

      <Card>
        <Collapsible title="Дополнительные сведения с упаковки" subtitle="Заполняйте только при наличии такой маркировки">
          <Choice label="Возрастное назначение" value={draft.life_stage} options={lifeStageOptions} onChange={(v) => update("life_stage", v)} />
          {draft.target_species === "dog" && (
            <Choice label="Размер собак по маркировке" value={draft.target_size} options={targetSizeOptions} onChange={(v) => update("target_size", v)} />
          )}
          <Choice label="Назначение рациона" value={draft.dietary_profile} options={dietaryProfileOptions} onChange={(v) => update("dietary_profile", v)} />
          <Choice label="Форма корма" value={draft.food_form} options={foodFormOptions} onChange={(v) => update("food_form", v)} />
          <TextField
            label="Калорийность, ккал на 100 г"
            value={draft.energy_kcal_per_100g ?? ""}
            onChangeText={(v) => update("energy_kcal_per_100g", numericValue(v) || null)}
            keyboardType="decimal-pad"
            inputMode="decimal"
            placeholder="Например, 380"
            hint="Введите только число — единица измерения уже указана в названии поля."
          />
          <Toggle label="На упаковке указано «для стерилизованных»" value={draft.is_for_neutered} onChange={(v) => update("is_for_neutered", v)} />
        </Collapsible>
      </Card>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {!canAnalyze && <Caption>Заполните название и состав.</Caption>}
      <Button title={analyzing ? "Анализируем…" : "Проанализировать состав"} icon={Search} loading={analyzing} disabled={!canAnalyze} onPress={analyze} />
        </View>

        <View style={[styles.resultColumn, !wide && styles.resultColumnNarrow]}>
          <AnalysisSummaryPanel
            analysis={analysis}
            onExpand={analysis ? () => router.push({ pathname: "/analysis/[id]", params: { id: String(analysis.id) } }) : undefined}
          />
        </View>
      </View>
    </Screen>
  );
});

function numericValue(value: string) {
  const cleaned = value.replace(/,/g, ".").replace(/[^\d.]/g, "");
  const [whole = "", ...fraction] = cleaned.split(".");
  return fraction.length > 0 ? `${whole}.${fraction.join("")}` : whole;
}

const styles = StyleSheet.create({
  header: { gap: space.sm },
  workspace: { gap: space.xl },
  workspaceWide: { flexDirection: "row", alignItems: "flex-start", gap: space.xxl },
  formColumn: { flex: 1, gap: space.xl, minWidth: 0 },
  resultColumn: { width: 440, gap: space.lg },
  resultColumnNarrow: { width: "100%" },
  gap: { gap: space.md },
  self: { alignSelf: "flex-start" },
  inline: { flexDirection: "row", alignItems: "center", gap: space.sm },
});
