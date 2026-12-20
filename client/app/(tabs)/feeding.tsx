import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { observer } from "mobx-react-lite";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, StyleSheet, View, useWindowDimensions } from "react-native";

import { CalendarDays, Plus, Utensils } from "@/components/icons";
import { DiaryTimeField } from "@/components/health/DiaryTimeField";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { SelectField } from "@/components/ui/SelectField";
import { Body, Caption, Display, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { Toggle } from "@/components/ui/Toggle";
import { radius, space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { apiClient, errorMessage } from "@/lib/api-client";
import { equalBaseShares, feedingApi, newRationItem, type FeedingPlan, type RationItem } from "@/lib/feeding";
import { foodsForRation, nextFeedingTime, sortFeedingTimes, recommendedMealCount, initialFeedingTimes } from "@/lib/feeding-options";
import { healthApi } from "@/lib/health-diary";
import { useUpdateDiaryBadge } from "@/lib/diary-badge";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";
import type { EnergyEstimate, Food } from "@/lib/types";

const purposeNames = { unknown: "Полнорационность не указана", complete: "Полнорационный корм", complementary: "Дополнительный корм", treat: "Лакомство" };
const numberInput = (value: string) => value.replace(/[^0-9.,]/g, "").replace(/,/g, ".");
const grams = (value: number) => new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 }).format(value);

export default observer(function FeedingScreen() {
  const theme = useTheme();
  const router = useRouter();
  const params = useLocalSearchParams<{ pet?: string }>();
  const updateBadge = useUpdateDiaryBadge();
  const wide = useWindowDimensions().width >= 1120;
  const [petId, setPetId] = useState<number>();
  const pet = petsStore.pets.find((item) => item.id === petId) ?? petsStore.pets[0];
  const recommendedMeals = recommendedMealCount(pet?.birth_date ?? "");
  const [refresh, setRefresh] = useState(0);
  const [plan, setPlan] = useState<FeedingPlan | null>(null);
  const [energy, setEnergy] = useState<EnergyEstimate | null>(null);
  const [foods, setFoods] = useState<Food[]>([]);
  const [items, setItems] = useState<RationItem[]>([newRationItem("base")]);
  const [times, setTimes] = useState(["08:00", "20:00"]);
  const [reminders, setReminders] = useState(false);
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const requestId = useRef(0);
  const hasBaseFood = editing ? items.some((item) => item.role === "base" && item.name.trim() && item.feeding_purpose === "complete") : !!plan;

  useEffect(() => {
    if (params.pet && Number.isInteger(Number(params.pet))) setPetId(Number(params.pet));
  }, [params.pet]);

  useFocusEffect(useCallback(() => {
    void petsStore.load();
    setRefresh((value) => value + 1);
    return () => { requestId.current += 1; };
  }, []));

  function fillDraft(value: FeedingPlan | null, availableFoods: Food[]) {
    setItems(value ? value.items.map((item) => ({ ...item,
      food_id: availableFoods.some((food) => food.id === item.food_id) ? item.food_id : null,
    })) : [newRationItem("base")]);
    setTimes(sortFeedingTimes(value?.feeding_times ?? initialFeedingTimes(recommendedMeals)));
    setReminders(value?.reminders_enabled ?? false);
  }

  useEffect(() => {
    if (!pet) return;
    const current = ++requestId.current;
    setLoading(true);
    setLoadFailed(false);
    setPlan(null);
    setEnergy(null);
    setError("");
    setSaved(false);
    Promise.all([feedingApi.current(pet.id), api.energy(pet.id), apiClient.get<Food[]>("/api/foods/?favorites=1")]).then(([plans, estimate, availableFoods]) => {
      if (requestId.current !== current) return;
      const value = plans[0] ?? null;
      setPlan(value);
      setEnergy(estimate);
      setFoods(availableFoods);
      fillDraft(value, availableFoods);
      setEditing(!value);
    }).catch((failure) => {
      if (requestId.current === current) {
        setError(errorMessage(failure, "Не удалось загрузить питание."));
        setLoadFailed(true);
      }
    }).finally(() => {
      if (requestId.current === current) setLoading(false);
    });
  }, [pet?.id, refresh]);

  function updateItem(index: number, changes: Partial<RationItem>) {
    setItems((current) => current.map((item, position) => position === index ? { ...item, ...changes } : item));
    setSaved(false);
  }

  function chooseFood(index: number, value: string) {
    const food = foods.find((item) => String(item.id) === value);
    if (!food) { updateItem(index, { food_id: null }); return; }
    updateItem(index, { food_id: food.id, name: [food.brand, food.name].filter(Boolean).join(" "),
      kcal_per_100g: food.energy_kcal_per_100g ?? "", feeding_purpose: food.feeding_purpose,
      energy_is_estimated: food.energy_is_estimated });
  }

  async function save() {
    if (!pet || saving) return;
    if (items.some((item) => !item.name.trim() || !Number.isFinite(Number(item.kcal_per_100g)) || Number(item.kcal_per_100g) <= 0)) {
      setError("У каждого продукта укажите название и калорийность на 100 г.");
      return;
    }
    if (times.some((time) => !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) || new Set(times).size !== times.length) {
      setError("Укажите разное время для каждого кормления в формате ЧЧ:ММ.");
      return;
    }
    const baseItems = items.filter((item) => item.role === "base");
    if (!baseItems.length || baseItems.some((item) => !Number.isFinite(Number(item.share_percent)) || Number(item.share_percent) <= 0)
      || Math.abs(baseItems.reduce((sum, item) => sum + Number(item.share_percent), 0) - 100) > 0.001) {
      setError("Доли основных кормов должны быть больше нуля и в сумме давать 100% калорий.");
      return;
    }
    if (items.some((item) => item.role === "treat" && (!Number.isFinite(Number(item.grams_per_day)) || Number(item.grams_per_day) < 0))) {
      setError("Укажите количество лакомства в граммах за сутки.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const value = await feedingApi.save({ pet: pet.id, items, feeding_times: times, reminders_enabled: reminders });
      setPlan(value);
      setEnergy(value.calculation.energy);
      fillDraft(value, foods);
      setEditing(false);
      setSaved(true);
      void healthApi.plans().then(updateBadge).catch(() => undefined);
    } catch (failure) {
      setError(errorMessage(failure, "Не удалось сохранить рацион."));
    } finally {
      setSaving(false);
    }
  }

  return <Screen safeTop>
    <View style={[styles.hero, { backgroundColor: theme.tint }]}>
      <View style={{ gap: space.sm }}>
        <Eyebrow style={{ color: theme.onTint }}>Ежедневное питание</Eyebrow>
        <Display style={{ color: theme.onTint }}>Питание</Display>
      </View>
      <Utensils size={38} color={theme.accent} />
    </View>
    {petsStore.pets.length ? <Choice label="Питомец" value={String(pet?.id)}
      options={petsStore.pets.map((item) => ({ value: String(item.id), label: item.name }))}
      onChange={(value) => { if (!saving) setPetId(Number(value)); }} /> : null}
    {!petsStore.loaded || loading ? <ActivityIndicator color={theme.tint} /> : !pet ? <Card>
      <Title>Добавьте питомца</Title><Body>Чтобы рассчитать порции, нам понадобятся его вес, возраст и другие сведения из профиля.</Body>
      <Button title="Добавить питомца" onPress={() => router.push("/pet/new")} />
    </Card> : loadFailed ? <Card>
      <Notice tone="error">{error || "Не удалось загрузить питание."}</Notice>
      <Button title="Повторить загрузку" variant="secondary" onPress={() => setRefresh((value) => value + 1)} />
    </Card> : <>
      {energy ? <View style={[styles.metrics, wide && styles.metricsWide]}>
        <Card style={styles.metric}><Caption>Ориентир в сутки · {pet.name}</Caption><Display>≈ {energy.daily_kcal} ккал</Display>
          <Caption>Вес: {grams(Number(pet.current_weight_kg))} кг</Caption></Card>
        <Card style={styles.metric}><Caption>Рекомендуется кормлений в день</Caption><Display>{recommendedMeals}</Display>
          <Caption>{`В расписании: ${editing ? times.length : plan?.feeding_times.length ?? 0}`}</Caption></Card>
      </View> : null}
      {error || petsStore.error ? <Notice tone="error">{error || petsStore.error}</Notice> : null}
      {saved ? <Notice>{`Рацион сохранён. ${plan?.reminders_enabled ? "Напоминания добавлены в журнал здоровья." : "Напоминания выключены."}`}</Notice> : null}
      {plan && !editing ? <>
        <Card>
          <View style={styles.sectionHeading}><Title>Текущий рацион</Title>
            <Button title="Изменить рацион" variant="secondary" onPress={() => { setEditing(true); setSaved(false); }} /></View>
          {plan.calculation.items.map((item, index) => <View key={index} style={[styles.productSummary, { borderColor: theme.separator }]}>
            <View style={{ flex: 1, minWidth: 160, gap: space.xs }}><Emphasis>{item.name}</Emphasis>
              <Caption>{item.role === "base" ? `Основной корм · ${item.share_percent}% калорий основного рациона` : "Лакомство / дополнение"}</Caption></View>
            <View style={{ alignItems: "flex-end", gap: space.xs }}><Title>{grams(item.daily_grams)} г / сутки</Title>
              <Caption>{item.role === "base" ? `≈ ${grams(item.meal_grams ?? 0)} г на кормление` : `${grams(item.daily_kcal)} ккал в сутки`}</Caption></View>
          </View>)}
          <Body>На основной корм: {grams(plan.calculation.base_kcal)} ккал. На лакомства: {grams(plan.calculation.treat_kcal)} ккал.</Body>
          {plan.calculation.warnings.map((warning) => <Notice key={warning} tone="warning">{warning}</Notice>)}
        </Card>
        <Card><Title>Расписание</Title><View style={styles.times}>
          {plan.feeding_times.map((time) => <View key={time} style={[styles.timeChip, { backgroundColor: theme.accentSoft }]}><Emphasis>{time}</Emphasis></View>)}
          </View><Body>{plan.reminders_enabled ? "Напоминания включены. Выполнение отмечается в журнале здоровья." : "Расписание сохранено без напоминаний."}</Body>
          {plan.reminders_enabled ? <Button title="Открыть журнал здоровья" icon={CalendarDays} variant="secondary" onPress={() => router.push("/health")} style={styles.start} /> : null}</Card>
      </> : <>
        <Card><Title>{plan ? "Изменить рацион" : "Рацион питомца"}</Title>
          {items.map((item, index) => <View key={index} style={[styles.productForm, { borderColor: theme.separator }]}>
            <View style={styles.sectionHeading}><Emphasis>{item.role === "base" ? "Основной корм" : "Лакомство / дополнение"}</Emphasis>
              {items.length > 1 ? <Button title="Убрать продукт" variant="plain" disabled={saving}
                onPress={() => setItems(equalBaseShares(items.filter((_, position) => position !== index)))} /> : null}</View>
            <SelectField label={`Продукт ${index + 1}`} value={item.food_id ? String(item.food_id) : "manual"} disabled={saving}
              options={[{ value: "manual", label: "Ввести вручную" }, ...foodsForRation(foods, item.role, pet.species)
                .map((food) => ({ value: String(food.id), label: [food.brand, food.name].filter(Boolean).join(" ") }))]}
              onChange={(value) => chooseFood(index, value)} />
            {!item.food_id ? <><TextField label={`Название продукта ${index + 1}`} value={item.name} editable={!saving}
              onChangeText={(name) => updateItem(index, { name })} maxLength={200} />
              <SelectField label={`Маркировка продукта ${index + 1}`} value={item.feeding_purpose} disabled={saving}
                options={Object.entries(purposeNames)
                  .filter(([value]) => item.role === "base" ? ["complete", "unknown"].includes(value) : value !== "complete")
                  .map(([value, label]) => ({ value, label }))}
                onChange={(value) => updateItem(index, { feeding_purpose: value as RationItem["feeding_purpose"] })} /></>
              : <Caption>{purposeNames[item.feeding_purpose]}</Caption>}
            {item.role === "base" && item.feeding_purpose !== "complete" ? <Caption tone="warning">Для основного рациона подтвердите маркировку «Полнорационный корм» по упаковке.</Caption> : null}
            <View style={styles.fields}>
              <View style={styles.field}><TextField label={`Ккал на 100 г · продукт ${index + 1}`} value={item.kcal_per_100g} editable={!saving} keyboardType="decimal-pad"
                onChangeText={(value) => updateItem(index, { kcal_per_100g: numberInput(value), energy_is_estimated: false })} /></View>
              <View style={styles.field}><TextField label={item.role === "base" ? `Доля суточных калорий, % · продукт ${index + 1}` : `Граммы в сутки · продукт ${index + 1}`}
                value={item.role === "base" ? item.share_percent : item.grams_per_day} editable={!saving} keyboardType="decimal-pad"
                onChangeText={(value) => updateItem(index, item.role === "base" ? { share_percent: numberInput(value) } : { grams_per_day: numberInput(value) })} /></View>
            </View>
            {item.energy_is_estimated ? <Caption tone="warning">Калорийность ориентировочная — проверьте по упаковке.</Caption> : null}
          </View>)}
          <View style={styles.actions}><Button title="Добавить основной корм" variant="secondary" icon={Plus} disabled={saving || items.length >= 10}
            onPress={() => setItems(equalBaseShares([...items, newRationItem("base")]))} />
            <Button title="Добавить лакомство" variant="plain" disabled={saving || items.length >= 10}
              onPress={() => setItems([...items, newRationItem("treat")])} /></View>
          <Button title="Перейти к анализу корма" variant="plain" disabled={saving} onPress={() => router.push("/food")} style={styles.start} />
        </Card>
        {hasBaseFood ? <Card><Title>Время кормления</Title>
          <View style={styles.times}>{times.map((time, index) => <View key={index} style={styles.timeField}>
            <DiaryTimeField value={time} disabled={saving} onBlur={() => setTimes((current) => sortFeedingTimes(current))}
              onChange={(value) => setTimes(times.map((old, position) => position === index ? value : old))} />
            {times.length > 1 ? <Button title="Убрать время" variant="plain" disabled={saving} onPress={() => setTimes(times.filter((_, position) => position !== index))} /> : null}
          </View>)}</View>
          <Button title="Добавить время" variant="secondary" disabled={saving || times.length >= 12}
            onPress={() => setTimes((current) => sortFeedingTimes([...current, nextFeedingTime(current)]))} style={styles.start} />
          <Toggle label="Напоминать в журнале здоровья" value={reminders} onChange={(value) => { if (!saving) setReminders(value); }} />
          <View style={styles.actions}><Button title="Сохранить и рассчитать порции" loading={saving} onPress={() => void save()} />
            {plan ? <Button title="Отмена" variant="plain" disabled={saving} onPress={() => { fillDraft(plan, foods); setEditing(false); setError(""); }} /> : null}</View>
        </Card> : null}
        {plan && !hasBaseFood ? <Button title="Отменить изменения" variant="plain" disabled={saving}
          onPress={() => { fillDraft(plan, foods); setEditing(false); setError(""); }} style={styles.start} /> : null}
      </>}
      <Card><Collapsible title="Как устроен расчёт">
        {energy ? <Body>{energy.explanation}. Энергия рассчитана по текущему весу и данным профиля.</Body> : null}
        <Body>Количество кормлений — возрастной ориентир. Расписание можно изменить с учётом привычек питомца и назначений ветеринара.</Body>
        <Body>Основной корм должен быть полнорационным. Выберите его из избранного или введите вручную. Избранное пополняется после анализа корма.</Body>
        <Body>Доли основных кормов задаются по калориям и в сумме составляют 100%. При добавлении корма доли распределяются поровну; их можно изменить.</Body>
        <Body>Из суточной энергии вычитаются лакомства. Граммы продукта = выделенные ккал × 100 / ккал на 100 г. Основная порция делится поровну между выбранными кормлениями.</Body>
        <Body>После изменения профиля расчёт обновляется при открытии раздела. Сохранение расписания обновляет его напоминания; выполненные кормления остаются в истории.</Body>
      </Collapsible></Card>
    </>}
  </Screen>;
});

const styles = StyleSheet.create({
  hero: { borderRadius: radius.lg, padding: space.xxl, flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: space.lg },
  metrics: { gap: space.lg },
  metricsWide: { flexDirection: "row" },
  metric: { flex: 1 },
  sectionHeading: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: space.md },
  productSummary: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: space.md, paddingVertical: space.lg, borderBottomWidth: 1 },
  productForm: { gap: space.md, borderWidth: 1, borderRadius: radius.md, padding: space.lg },
  fields: { flexDirection: "row", flexWrap: "wrap", gap: space.lg },
  field: { flex: 1, minWidth: 180 },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  times: { flexDirection: "row", flexWrap: "wrap", gap: space.lg },
  timeField: { gap: space.xs, width: 170 },
  timeChip: { paddingHorizontal: space.lg, paddingVertical: space.md, borderRadius: radius.pill },
  start: { alignSelf: "flex-start" },
});
