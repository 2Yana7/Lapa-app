import { useFocusEffect } from "expo-router";
import { observer } from "mobx-react-lite";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Image,
  Platform,
  Pressable,
  StyleSheet,
  useWindowDimensions,
  View,
} from "react-native";
import Svg, { Circle, Line, Path, Rect, Text as SvgText } from "react-native-svg";

import { CalendarDays, Pencil, Plus, Scale, Trash } from "@/components/icons";
import { WeightGoalEditor } from "@/components/pets/WeightGoalEditor";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { DateField } from "@/components/ui/DateField";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { radius, space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme, type Theme } from "@/lib/theme";
import type { Pet, WeightRecord } from "@/lib/types";

type GoalRange = { lower: number; upper: number };
type ChartPeriod = "30" | "90" | "all";
const chartPeriods = [
  { value: "30", label: "30 дней" },
  { value: "90", label: "90 дней" },
  { value: "all", label: "Весь период" },
] as const;

type MeasurementEdit = {
  id: number;
  date: string;
  weight: string;
  notes: string;
};

export default observer(function WeightScreen() {
  const theme = useTheme();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const [selectedPetId, setSelectedPetId] = useState<number | null>(null);
  const [history, setHistory] = useState<{
    petId: number;
    records: WeightRecord[] | null;
    error: string;
  } | null>(null);
  const requestId = useRef(0);
  const [date, setDate] = useState(todayIso());
  const [weight, setWeight] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [edit, setEdit] = useState<MeasurementEdit | null>(null);
  const [editError, setEditError] = useState("");
  const [chartPeriod, setChartPeriod] = useState<ChartPeriod>("all");

  useFocusEffect(useCallback(() => {
    void petsStore.load();
  }, []));

  useEffect(() => {
    if (selectedPetId !== null && petsStore.byId(selectedPetId)) return;
    setSelectedPetId(petsStore.pets[0]?.id ?? null);
  }, [selectedPetId, petsStore.pets]);

  const loadRecords = useCallback(async () => {
    if (selectedPetId === null) return;
    const id = ++requestId.current;
    setHistory({ petId: selectedPetId, records: null, error: "" });
    try {
      const loaded = await api.weightRecords(selectedPetId);
      if (id === requestId.current) {
        setHistory({ petId: selectedPetId, records: loaded, error: "" });
      }
    } catch (loadError) {
      if (id === requestId.current) {
        setHistory({
          petId: selectedPetId,
          records: null,
          error: errorMessage(loadError, "Не удалось загрузить историю веса"),
        });
      }
    }
  }, [selectedPetId]);

  useFocusEffect(
    useCallback(() => {
      void loadRecords();
      return () => { requestId.current += 1; };
    }, [loadRecords]),
  );

  const selectedPet = selectedPetId === null ? undefined : petsStore.byId(selectedPetId);
  const activeHistory = history?.petId === selectedPetId ? history : null;
  const records = activeHistory?.records ?? null;
  const normalizedWeight = weight.trim().replace(",", ".");
  const validWeight = /^\d{1,4}(?:\.\d{1,2})?$/.test(normalizedWeight) && Number(normalizedWeight) > 0;
  const busy = saving || deletingId !== null;
  const orderedRecords = useMemo(
    () => [...(records ?? [])].sort((a, b) => Date.parse(a.measured_at) - Date.parse(b.measured_at) || a.id - b.id),
    [records],
  );
  const chartRecords = chartPeriod === "all"
    ? orderedRecords
    : recordsSince(orderedRecords, Number(chartPeriod));
  const latest = orderedRecords.at(-1);
  const first = orderedRecords[0];
  const goal = selectedPet?.weight_goal_min_kg && selectedPet.weight_goal_max_kg
    ? { lower: Number(selectedPet.weight_goal_min_kg), upper: Number(selectedPet.weight_goal_max_kg) }
    : null;
  const currentWeight = selectedPet?.current_weight_kg;
  const goalStart = selectedPet?.weight_goal_start_kg;
  const goalLabel = goal && (goal.lower === goal.upper
    ? `${formatWeight(goal.lower)} кг`
    : `${formatWeight(goal.lower)}–${formatWeight(goal.upper)} кг`);
  const comparison = first && latest && first.id !== latest.id ? {
    change: weightDifference(first, latest),
    detail: `Было ${formatWeight(first.weight_kg)} кг → стало ${formatWeight(latest.weight_kg)} кг`,
  } : null;

  const submit = async () => {
    if (!selectedPet || !date || date > todayIso() || !validWeight || busy) return;
    setSaving(true);
    setError("");
    try {
      await api.createWeightRecord({
        pet: selectedPet.id,
        measured_at: measurementIso(date),
        weight_kg: normalizedWeight,
        notes: notes.trim(),
      });
      setWeight("");
      setNotes("");
      setDate(todayIso());
      await Promise.all([loadRecords(), petsStore.load()]);
    } catch (saveError) {
      setError(errorMessage(saveError, "Не удалось сохранить измерение"));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (record: WeightRecord) => {
    if (busy || !(await confirmRemoval())) return;
    setDeletingId(record.id);
    setError("");
    try {
      await api.deleteWeightRecord(record.id);
      await Promise.all([loadRecords(), petsStore.load()]);
    } catch (removeError) {
      setError(errorMessage(removeError, "Не удалось удалить измерение"));
    } finally {
      setDeletingId(null);
    }
  };

  function startEditing(record: WeightRecord) {
    setEdit({
      id: record.id,
      date: dateIso(new Date(record.measured_at)),
      weight: formatWeight(record.weight_kg),
      notes: record.notes,
    });
    setEditError("");
  }

  async function saveEdit(record: WeightRecord) {
    if (busy || edit?.id !== record.id) return;
    const value = edit.weight.trim().replace(",", ".");
    if (!/^\d{1,4}(?:\.\d{1,2})?$/.test(value) || Number(value) <= 0) {
      setEditError("Введите вес в килограммах, например 4,25.");
      return;
    }
    if (!edit.date || edit.date > todayIso()) {
      setEditError("Укажите дату измерения не позднее сегодняшней.");
      return;
    }
    const dateChanged = !record.is_initial && edit.date !== dateIso(new Date(record.measured_at));

    setSaving(true);
    setEditError("");
    try {
      await api.updateWeightRecord(record.id, {
        weight_kg: value,
        notes: edit.notes.trim(),
        ...(dateChanged ? { measured_at: measurementIso(edit.date) } : {}),
      });
      setEdit(null);
      await Promise.all([loadRecords(), petsStore.load()]);
    } catch (failure) {
      setEditError(errorMessage(failure, "Не удалось сохранить изменения"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Screen safeTop>
      <View style={[styles.hero, wide && styles.heroWide]}>
        <View style={[styles.heroBubble, styles.heroBubbleLarge]} />
        <View style={[styles.heroBubble, styles.heroBubbleSmall]} />
        <View style={styles.heroCopy}>
          <Eyebrow style={styles.heroEyebrow}>Вес питомца</Eyebrow>
          <Display style={styles.heroTitle}>Как меняется вес</Display>
          <Body style={styles.heroText}>
            Записывайте вес, чтобы замечать изменения со временем.
          </Body>
        </View>
        <View style={styles.heroIcon}>
          <Scale color="#080B32" size={32} />
        </View>
      </View>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {petsStore.error ? (
        <Card>
          <Notice tone="error">{petsStore.error}</Notice>
          <Button title="Повторить загрузку питомцев" variant="secondary" onPress={() => void petsStore.load()} />
        </Card>
      ) : null}

      {!petsStore.loaded ? (
        <ActivityIndicator color={theme.tint} />
      ) : petsStore.pets.length === 0 ? (
        <Card muted style={styles.empty}>
          <Scale color={theme.accent} size={38} />
          <Title>Сначала добавьте питомца</Title>
          <Body tone="muted" style={styles.center}>
            Добавьте профиль питомца — его первый вес уже появится на графике.
          </Body>
        </Card>
      ) : (
        <>
          <PetSelector pets={petsStore.pets} value={selectedPetId} disabled={busy} onChange={(id) => {
            if (id === selectedPetId) return;
            requestId.current += 1;
            setSelectedPetId(id);
            setWeight("");
            setNotes("");
            setDate(todayIso());
            setEdit(null);
            setEditError("");
            setError("");
          }} />

          <View style={[styles.summaryGrid, !wide && styles.summaryStack]}>
            <SummaryCard label="Текущий вес" value={currentWeight ? `${formatWeight(currentWeight)} кг` : "—"} />
            <SummaryCard
              label="От первого взвешивания"
              value={records === null ? "—" : comparison ? signedWeight(comparison.change) : "Нужно 2 измерения"}
              detail={comparison?.detail}
              tone={comparison ? "default" : "muted"}
            />
            <SummaryCard label="Измерений" value={records === null ? "—" : String(records.length)} />
          </View>

          {activeHistory?.error ? (
            <Card>
              <Notice tone="error">{activeHistory.error}</Notice>
              <Button title="Повторить загрузку истории" variant="secondary" onPress={() => void loadRecords()} />
            </Card>
          ) : records === null ? (
            <ActivityIndicator color={theme.tint} />
          ) : (
            <View style={[styles.mainGrid, wide && styles.mainGridWide]}>
              <View style={styles.chartColumn}>
                <Card style={styles.chartCard}>
                  <View style={styles.sectionHeading}>
                    <View>
                      <Title>График веса</Title>
                      <Caption>{selectedPet?.name}</Caption>
                    </View>
                  </View>
                  <Choice label="Период графика" options={chartPeriods} value={chartPeriod} onChange={setChartPeriod} />
                  {chartRecords.length < orderedRecords.length ? (
                    <View style={{ gap: space.xs, alignItems: "flex-start" }}>
                      <Caption>{`В выбранном периоде ${chartRecords.length} из ${orderedRecords.length} измерений`}</Caption>
                      <Button title="Показать весь период" variant="plain" onPress={() => setChartPeriod("all")} />
                    </View>
                  ) : null}
                  {chartRecords.length === 0 ? (
                    <View style={styles.chartEmpty}>
                      <Scale color={theme.accent} size={32} />
                      <Emphasis>{orderedRecords.length ? "Нет замеров за этот период" : "Пока нет измерений"}</Emphasis>
                      <Caption style={styles.center}>
                        {orderedRecords.length ? "Выберите более длинный период." : "Добавьте первое измерение, чтобы увидеть график."}
                      </Caption>
                    </View>
                  ) : (
                    <WeightChart key={chartPeriod} records={chartRecords} goal={goal} />
                  )}
                  {orderedRecords.length ? <WeightSummary records={orderedRecords} goal={goal} /> : null}
                  {goal && goalStart && currentWeight ? (
                    <Caption>
                      {`С начала цели: ${signedWeight(Number(currentWeight) - Number(goalStart))} (с ${formatWeight(goalStart)} до ${formatWeight(currentWeight)} кг).`}
                    </Caption>
                  ) : null}
                  {selectedPet ? (
                    <WeightGoalEditor
                      key={selectedPet.id}
                      pet={selectedPet}
                      subtitle={goalLabel || undefined}
                    />
                  ) : null}
                </Card>

                {orderedRecords.length > 0 ? (
                  <Card style={styles.historyCard}>
                    <Title>Записи</Title>
                    <View style={styles.recordList}>
                      {[...orderedRecords].reverse().map((record) => (
                        <View key={record.id} style={[styles.recordRow, { borderBottomColor: theme.separator }]}>
                          <View style={[styles.dateMark, { backgroundColor: theme.accentSoft }]}>
                            <CalendarDays color={theme.tint} size={18} />
                          </View>
                          <View style={styles.recordCopy}>
                            <Emphasis>{formatWeight(record.weight_kg)} кг</Emphasis>
                            {record.is_initial ? <Caption>Начальный замер</Caption> : null}
                            <Caption>{formatDate(record.measured_at)}</Caption>
                            {record.notes ? <Body>{record.notes}</Body> : null}
                            {edit?.id === record.id ? (
                              <View style={styles.initialEdit}>
                                {!record.is_initial ? (
                                  <DateField
                                    label="Дата замера"
                                    value={edit.date}
                                    onChange={(date) => setEdit({ ...edit, date })}
                                    maximumDate={new Date()}
                                  />
                                ) : null}
                                <TextField
                                  label={record.is_initial ? "Начальный вес, кг" : "Вес замера, кг"}
                                  value={edit.weight}
                                  onChangeText={(weight) => setEdit({ ...edit, weight })}
                                  keyboardType="decimal-pad"
                                  editable={!busy}
                                />
                                <TextField
                                  label="Заметка к замеру"
                                  value={edit.notes}
                                  onChangeText={(notes) => setEdit({ ...edit, notes })}
                                  maxLength={500}
                                  editable={!busy}
                                />
                                {editError ? <Notice tone="error">{editError}</Notice> : null}
                                <View style={styles.initialActions}>
                                  <Button title="Сохранить" variant="secondary" loading={saving} disabled={busy} onPress={() => void saveEdit(record)} />
                                  <Button title="Отмена" variant="plain" disabled={busy} onPress={() => {
                                    setEdit(null);
                                    setEditError("");
                                  }} />
                                </View>
                              </View>
                            ) : null}
                          </View>
                          {edit?.id !== record.id ? <View style={styles.recordActions}>
                            <Pressable
                              accessibilityRole="button"
                              accessibilityLabel={record.is_initial ? "Изменить начальный вес" : `Изменить замер за ${formatDate(record.measured_at)}`}
                              disabled={busy}
                              onPress={() => startEditing(record)}
                              style={({ pressed }) => [styles.deleteButton, { borderColor: theme.separator }, pressed && styles.pressed]}
                            >
                              <Pencil color={theme.tint} size={17} />
                            </Pressable>
                            {!record.is_initial ? (
                              <Pressable
                                accessibilityRole="button"
                                accessibilityLabel={`Удалить измерение ${formatDate(record.measured_at)}`}
                                disabled={busy}
                                onPress={() => void remove(record)}
                                style={({ pressed }) => [styles.deleteButton, { borderColor: theme.separator }, pressed && styles.pressed]}
                              >
                                {deletingId === record.id ? (
                                  <ActivityIndicator color={theme.destructive} size="small" />
                                ) : (
                                  <Trash color={theme.destructive} size={17} />
                                )}
                              </Pressable>
                            ) : null}
                          </View> : null}
                        </View>
                      ))}
                    </View>
                  </Card>
                ) : null}
              </View>

              <Card style={[styles.formCard, wide && styles.formCardWide]}>
                <Title>Новое измерение</Title>
                <Body tone="muted">
                  Последняя по дате запись обновит вес в профиле {selectedPet?.name}.
                </Body>
                <DateField label="Дата измерения" value={date} onChange={setDate} maximumDate={new Date()} />
                <TextField
                  label="Вес, кг"
                  value={weight}
                  onChangeText={setWeight}
                  placeholder={selectedPet?.current_weight_kg ?? "Например, 4.2"}
                  keyboardType="decimal-pad"
                />
                <TextField
                  label="Заметка"
                  value={notes}
                  onChangeText={setNotes}
                  placeholder="Например, утреннее измерение"
                  maxLength={500}
                />
                <Button
                  title="Сохранить измерение"
                  icon={Plus}
                  loading={saving}
                  disabled={!date || date > todayIso() || !validWeight || busy}
                  onPress={() => void submit()}
                />
              </Card>
            </View>
          )}
        </>
      )}
    </Screen>
  );
});

function PetSelector({ pets, value, disabled, onChange }: {
  pets: Pet[];
  value: number | null;
  disabled: boolean;
  onChange: (id: number) => void;
}) {
  const theme = useTheme();

  return (
    <View style={styles.selectorWrap}>
      <Caption>Питомец</Caption>
      <View style={styles.petChips} accessibilityRole="radiogroup">
        {pets.map((pet) => {
          const selected = pet.id === value;
          return (
            <Pressable
              key={pet.id}
              accessibilityRole="radio"
              accessibilityState={{ checked: selected, disabled }}
              disabled={disabled}
              onPress={() => onChange(pet.id)}
              style={({ pressed }) => [
                styles.petChip,
                { backgroundColor: selected ? theme.tint : theme.card, borderColor: selected ? theme.tint : theme.ruleStrong },
                pressed && styles.pressed,
              ]}
            >
              {pet.avatar_url ? (
                <Image source={{ uri: pet.avatar_url }} style={styles.petAvatar} />
              ) : (
                <View style={[styles.petAvatar, styles.petAvatarFallback, { backgroundColor: theme.accentSoft }]}>
                  <Caption tone="default">{pet.species === "cat" ? "К" : "С"}</Caption>
                </View>
              )}
              <Body style={{ color: selected ? theme.onTint : theme.text }}>{pet.name}</Body>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

function SummaryCard({ label, value, detail, tone = "default" }: {
  label: string;
  value: string;
  detail?: string;
  tone?: "default" | "muted" | "accent";
}) {
  return (
    <Card style={styles.summaryCard}>
      <Caption>{label}</Caption>
      <Title tone={tone}>{value}</Title>
      {detail ? <Caption>{detail}</Caption> : null}
    </Card>
  );
}

function recordsSince(records: WeightRecord[], days: number) {
  const start = new Date();
  start.setDate(start.getDate() - (days - 1));
  start.setHours(0, 0, 0, 0);
  return records.filter((record) => Date.parse(record.measured_at) >= start.getTime());
}

function WeightSummary({ records, goal }: { records: WeightRecord[]; goal: GoalRange | null }) {
  const recent = recordsSince(records, 30);
  const trend = recent.length >= 2
    ? `По замерам за последние 30 дней: ${signedWeight(weightDifference(recent[0], recent[recent.length - 1]))}.`
    : "Для сравнения за последние 30 дней нужны два замера.";
  let goalStatus = "";
  if (goal && goal.lower === goal.upper) {
    const delta = Number(records[records.length - 1].weight_kg) - goal.lower;
    goalStatus = delta === 0
      ? "Последний замер совпадает с целью."
      : `Последний замер на ${formatWeight(Math.abs(delta))} кг ${delta > 0 ? "выше" : "ниже"} цели.`;
  } else if (goal) {
    const last = records.slice(-3);
    const inRange = last.filter((record) => {
      const value = Number(record.weight_kg);
      return value >= goal.lower && value <= goal.upper;
    }).length;
    if (inRange === 3) {
      goalStatus = "Все три последних замера в диапазоне.";
    } else {
      const value = Number(last[last.length - 1].weight_kg);
      const position = value < goal.lower ? "ниже диапазона" : value > goal.upper ? "выше диапазона" : "в диапазоне";
      goalStatus = `Последний замер ${position}.`;
    }
  }
  return <Caption>{[trend, goalStatus].filter(Boolean).join(" ")}</Caption>;
}

function WeightChart({ records, goal }: { records: WeightRecord[]; goal: GoalRange | null }) {
  const theme = useTheme();
  const [width, setWidth] = useState(600);
  const [hovered, setHovered] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const chartWidth = width;
  const height = 230;
  const left = 42;
  const right = 18;
  const top = 22;
  const bottom = 42;
  const values = records.map((record) => Number(record.weight_kg));
  if (goal) values.push(goal.lower, goal.upper);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const padding = Math.max((high - low) * 0.15, 0.1);
  const min = Math.max(0, low - padding);
  const max = high + padding;
  const plotWidth = chartWidth - left - right;
  const plotHeight = height - top - bottom;
  const timestamps = records.map((record) => Date.parse(record.measured_at));
  const start = timestamps[0];
  const duration = timestamps[timestamps.length - 1] - start;
  const x = (index: number) => left + (duration ? (timestamps[index] - start) / duration : 0.5) * plotWidth;
  const y = (value: number) => top + ((max - value) / (max - min)) * plotHeight;
  const path = records.map((record, index) => `${index === 0 ? "M" : "L"} ${x(index)} ${y(Number(record.weight_kg))}`).join(" ");
  const last = records.length - 1;
  const labels = [...new Set([0, last])].filter(
    (index) => index === 0 || shortDate(records[0].measured_at) !== shortDate(records[index].measured_at),
  );
  const activeId = hovered ?? focused ?? selected;
  const activeIndex = records.findIndex((record) => record.id === activeId);
  const active = records[activeIndex];
  const tooltipWidth = 174;
  const activeY = active ? y(Number(active.weight_kg)) : 0;

  return (
    <View style={styles.chart} onLayout={(event) => setWidth(event.nativeEvent.layout.width)}>
      <Svg width="100%" height={height} viewBox={`0 0 ${chartWidth} ${height}`}>
        {goal && goal.lower === goal.upper ? (
          <Line x1={left} x2={left + plotWidth} y1={y(goal.lower)} y2={y(goal.lower)} stroke={theme.positive} strokeDasharray="5 4" />
        ) : goal ? (
          <Rect x={left} y={y(goal.upper)} width={plotWidth} height={y(goal.lower) - y(goal.upper)} fill={theme.positiveSoft} />
        ) : null}
        {[0, 0.5, 1].map((ratio) => {
          const lineY = top + ratio * plotHeight;
          const labelValue = max - ratio * (max - min);
          return (
            <Fragment key={ratio}>
              <Line x1={left} x2={chartWidth - right} y1={lineY} y2={lineY} stroke={theme.separator} strokeWidth={1} />
              <SvgText x={left - 8} y={lineY + 4} textAnchor="end" fontSize={11} fill={theme.secondaryText}>
                {formatWeight(labelValue)}
              </SvgText>
            </Fragment>
          );
        })}
        {records.length > 1 ? <Path d={path} fill="none" stroke={theme.accent} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" /> : null}
        {records.map((record, index) => (
          <Circle key={record.id} cx={x(index)} cy={y(Number(record.weight_kg))} r={activeId === record.id ? 8 : 6} fill={theme.card} stroke={theme.tint} strokeWidth={3} />
        ))}
        {labels.map((index) => (
          <SvgText key={index} x={x(index)} y={height - 12} textAnchor="middle" fontSize={11} fill={theme.secondaryText}>
            {shortDate(records[index].measured_at)}
          </SvgText>
        ))}
      </Svg>
      {records.map((record, index) => (
        <Pressable
          key={record.id}
          accessibilityRole="button"
          accessibilityLabel={`${record.is_initial ? "Начальный замер, " : ""}${formatWeight(record.weight_kg)} кг, ${formatDate(record.measured_at)}`}
          onHoverIn={() => setHovered(record.id)}
          onHoverOut={() => setHovered(null)}
          onFocus={() => setFocused(record.id)}
          onBlur={() => setFocused(null)}
          onPress={() => setSelected((id) => id === record.id ? null : record.id)}
          style={[styles.chartPoint, { left: x(index) - 14, top: y(Number(record.weight_kg)) - 14 }]}
        />
      ))}
      {active ? (
        <View pointerEvents="none" style={[
          styles.chartTooltip,
          {
            width: tooltipWidth,
            left: Math.max(0, Math.min(chartWidth - tooltipWidth, x(activeIndex) - tooltipWidth / 2)),
            top: activeY < 79 ? activeY + 14 : activeY - 68,
            backgroundColor: theme.card,
            borderColor: theme.ruleStrong,
          },
        ]}>
          <Emphasis>{formatWeight(active.weight_kg)} кг</Emphasis>
          <Caption>{formatDate(active.measured_at)}</Caption>
        </View>
      ) : null}
    </View>
  );
}

function todayIso() {
  return dateIso(new Date());
}

function dateIso(date: Date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function measurementIso(date: string) {
  return date === todayIso() ? new Date().toISOString() : new Date(`${date}T12:00:00`).toISOString();
}

function formatWeight(value: string | number) {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value));
}

function signedWeight(value: number) {
  const rounded = Math.round(value * 100) / 100 || 0;
  return `${rounded > 0 ? "+" : ""}${formatWeight(rounded)} кг`;
}

function weightDifference(first: WeightRecord, last: WeightRecord) {
  return Math.round((Number(last.weight_kg) - Number(first.weight_kg)) * 100) / 100;
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });
}

function shortDate(value: string) {
  return new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit" });
}

function confirmRemoval() {
  if (Platform.OS === "web") {
    return Promise.resolve(window.confirm("Удалить это измерение веса?"));
  }
  return new Promise<boolean>((resolve) => {
    Alert.alert("Удалить измерение?", "Запись исчезнет из истории веса.", [
      { text: "Отмена", style: "cancel", onPress: () => resolve(false) },
      { text: "Удалить", style: "destructive", onPress: () => resolve(true) },
    ]);
  });
}

const styles = StyleSheet.create({
  hero: { minHeight: 250, borderRadius: 32, padding: space.xxl, overflow: "hidden", backgroundColor: "#080B32", justifyContent: "space-between", gap: space.xl },
  heroWide: { minHeight: 280, padding: 42, flexDirection: "row", alignItems: "flex-end" },
  heroCopy: { flex: 1, maxWidth: 760, gap: space.sm, zIndex: 1 },
  heroEyebrow: { color: "#ECAAC5" },
  heroTitle: { color: "#FFFDFC" },
  heroText: { color: "rgba(255,255,255,0.72)", maxWidth: 620 },
  heroIcon: { width: 72, height: 72, borderRadius: 24, backgroundColor: "#ECAAC5", alignItems: "center", justifyContent: "center", zIndex: 1 },
  heroBubble: { position: "absolute", borderRadius: radius.pill, backgroundColor: "rgba(236,170,197,0.11)" },
  heroBubbleLarge: { width: 280, height: 280, right: -75, top: -150 },
  heroBubbleSmall: { width: 130, height: 130, right: 180, bottom: -80 },
  empty: { alignItems: "center", paddingVertical: space.xxxl },
  center: { textAlign: "center" },
  selectorWrap: { gap: space.sm },
  petChips: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  petChip: { minHeight: 48, borderWidth: 1, borderRadius: radius.pill, paddingHorizontal: space.sm, paddingRight: space.lg, flexDirection: "row", alignItems: "center", gap: space.sm },
  petAvatar: { width: 34, height: 34, borderRadius: radius.pill },
  petAvatarFallback: { alignItems: "center", justifyContent: "center" },
  pressed: { opacity: 0.72 },
  summaryGrid: { flexDirection: "row", gap: space.lg },
  summaryStack: { flexDirection: "column" },
  summaryCard: { flex: 1, minWidth: 180, boxShadow: "none" },
  mainGrid: { gap: space.lg },
  mainGridWide: { flexDirection: "row", alignItems: "flex-start" },
  chartColumn: { flex: 1, gap: space.lg, minWidth: 0 },
  chartCard: { minHeight: 330 },
  sectionHeading: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  chart: { width: "100%", minHeight: 230, marginTop: space.sm },
  chartPoint: { position: "absolute", width: 28, height: 28, borderRadius: radius.pill },
  chartTooltip: { position: "absolute", borderRadius: radius.md, borderWidth: 1, paddingHorizontal: space.md, paddingVertical: space.sm },
  chartEmpty: { minHeight: 230, alignItems: "center", justifyContent: "center", gap: space.sm },
  formCard: { gap: space.lg },
  formCardWide: { width: 360, alignSelf: "flex-start" },
  historyCard: { gap: space.lg },
  recordList: { gap: 0 },
  recordRow: { flexDirection: "row", alignItems: "center", gap: space.md, paddingVertical: space.md, borderBottomWidth: StyleSheet.hairlineWidth },
  dateMark: { width: 42, height: 42, borderRadius: radius.md, alignItems: "center", justifyContent: "center" },
  recordCopy: { flex: 1, gap: 1 },
  recordActions: { flexDirection: "row", gap: space.xs },
  initialEdit: { marginTop: space.sm, gap: space.sm },
  initialActions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  deleteButton: { width: 38, height: 38, borderWidth: 1, borderRadius: radius.pill, alignItems: "center", justifyContent: "center" },
});
