import { useFocusEffect, useRouter } from "expo-router";
import { observer } from "mobx-react-lite";
import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, StyleSheet, View, useWindowDimensions } from "react-native";

import { Bell, CalendarDays, Check, ChevronRight, Pencil, Plus } from "@/components/icons";
import { DiaryCalendar } from "@/components/health/DiaryCalendar";
import { DiaryMarker, type DiaryMark } from "@/components/health/DiaryMarker";
import { DiaryEntryForm, type DiaryFormOptions } from "@/components/health/DiaryEntryForm";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Toggle } from "@/components/ui/Toggle";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { useUpdateDiaryBadge } from "@/lib/diary-badge";
import { dateForDay, dayKey, healthApi, intervalText, kindLabel, readInterval, reminderIsDue, timeOf, type DiaryEntry, type DiaryMode } from "@/lib/health-diary";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";

const fullDate = new Intl.DateTimeFormat("ru-RU", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const shortDate = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "short", year: "numeric" });

export default observer(function HealthScreen() {
  const router = useRouter();
  const updateBadge = useUpdateDiaryBadge();
  const theme = useTheme();
  const wide = useWindowDimensions().width >= 1080;
  const [clock, setClock] = useState(() => new Date());
  const today = dayKey(clock);
  const [day, setDay] = useState(today);
  const [month, setMonth] = useState(() => dateForDay(today));
  const [petId, setPetId] = useState<number>(0);
  const [targetIds, setTargetIds] = useState<number[] | null>(null);
  const [entries, setEntries] = useState<DiaryEntry[] | null>(null);
  const [error, setError] = useState("");
  const [bellOpen, setBellOpen] = useState(false);
  const [overview, setOverview] = useState(true);
  const [highlight, setHighlight] = useState<number>();
  const [form, setForm] = useState<DiaryFormOptions | null>(null);
  const [savedPlanDate, setSavedPlanDate] = useState<string>();
  const [cancelTarget, setCancelTarget] = useState<string>();
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState("");
  const request = useRef(0);

  const load = useCallback(async () => {
    const current = ++request.current;
    setError("");
    try {
      const [plans, history] = await Promise.all([healthApi.plans(), healthApi.history()]);
      const result: DiaryEntry[] = [
        ...plans.map((plan) => ({
          ...plan, timestamp: plan.due_at, date: dayKey(new Date(plan.due_at)), mode: "plan" as const,
          automatic: plan.preparation_for != null,
        })),
        ...history.map((event) => ({
          ...event, timestamp: event.occurred_at, date: dayKey(new Date(event.occurred_at)), mode: "history" as const,
          is_rabies: event.metadata?.is_rabies === true, valid_until: null, preparation_days: null,
          automatic: event.metadata?.automatic === true,
          recurrence_rule: event.metadata?.recurrence_rule ?? "",
        })),
      ];
      if (current === request.current) {
        setEntries(result);
        updateBadge(plans);
      }
    } catch (failure) {
      if (current === request.current) setError(errorMessage(failure, "Не удалось загрузить журнал."));
    }
  }, [updateBadge]);

  useFocusEffect(useCallback(() => {
    setOverview(true);
    setClock(new Date());
    const timer = setInterval(() => setClock(new Date()), 30000);
    void petsStore.load();
    void load();
    return () => {
      clearInterval(timer);
      request.current += 1;
    };
  }, [load]));

  const pet = petsStore.pets.find((item) => item.id === petId) ?? petsStore.pets[0];
  const allPets = petId === 0;
  const selectedTargets = allPets ? petsStore.pets.filter((item) => targetIds === null || targetIds.includes(item.id)) : pet ? [pet] : [];
  const petColor = (id: number) => `hsl(${Math.round(id * 137.508) % 360}, 48%, 43%)`;
  const petEntries = (entries ?? []).filter((entry) => allPets || entry.pet === pet?.id)
    .sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp));
  const historyDays = new Set(petEntries.filter((entry) => entry.mode === "history").map((entry) => entry.date));
  const planDays = new Set(petEntries.filter((entry) => entry.mode === "plan" && !entry.automatic).map((entry) => entry.date));
  const automaticDays = new Set(petEntries.filter((entry) => entry.mode === "plan" && entry.automatic).map((entry) => entry.date));
  const eventMarkers = new Map<string, DiaryMark[]>();
  const eventPreviews = new Map<string, Array<{ title: string; time: string }>>();
  petEntries.forEach((entry) => {
    const markers = eventMarkers.get(entry.date) ?? [];
    markers.push({ status: entry.mode === "history" ? "done" : entry.automatic ? "automatic" : "planned",
      overdue: entry.mode === "plan" && reminderIsDue(entry.timestamp, entry.recurrence_rule, clock),
      color: entry.color || (allPets ? petColor(entry.pet) : undefined), repeated: !!entry.recurrence_rule || !!entry.series_id && entry.mode === "history" });
    eventMarkers.set(entry.date, markers);
    const previews = eventPreviews.get(entry.date) ?? [];
    previews.push({ title: allPets ? `${petsStore.byId(entry.pet)?.name ?? "Питомец"}: ${entry.title}` : entry.title, time: timeOf(entry.timestamp) });
    eventPreviews.set(entry.date, previews);
  });
  const dayEntries = petEntries.filter((entry) => entry.date === day).sort((first, second) => {
    if (first.mode === "plan" && first.id === highlight) return -1;
    if (second.mode === "plan" && second.id === highlight) return 1;
    const difference = Date.parse(first.timestamp) - Date.parse(second.timestamp);
    return difference;
  });
  const due = (entries ?? []).filter((entry) => entry.mode === "plan" && reminderIsDue(entry.timestamp, entry.recurrence_rule, clock));

  function selectDay(value: string) {
    setTargetIds(null);
    setOverview(false);
    setDay(value);
    setMonth(dateForDay(value));
    setHighlight(undefined);
    setSavedPlanDate(undefined);
    setCancelTarget(undefined);
    setCancelError("");
  }

  function selectMonth(value: Date) {
    const year = value.getFullYear();
    const nextMonth = value.getMonth();
    const maxDay = new Date(year, nextMonth + 1, 0).getDate();
    const number = Math.min(dateForDay(day).getDate(), maxDay);
    setDay(dayKey(new Date(year, nextMonth, number)));
    setMonth(value);
    setHighlight(undefined);
  }

  function showReminder(entry: DiaryEntry) {
    setPetId(entry.pet);
    selectDay(entry.date);
    setHighlight(entry.id);
    setBellOpen(false);
  }

  function openNew(mode: DiaryMode) {
    if (!selectedTargets.length) return;
    setSavedPlanDate(undefined);
    setForm({ mode, pet: selectedTargets[0].id, date: day, targets: selectedTargets.map(({ id, name }) => ({ id, name })) });
  }

  function planNext(entry: DiaryEntry) {
    setForm({ mode: "plan", pet: entry.pet, date: "", nextFrom: entry, targets: form?.targets });
  }

  async function cancelEntry(entry: DiaryEntry, scope: "occurrence" | "future") {
    if (cancelling) return;
    setCancelling(true);
    setCancelError("");
    try {
      await healthApi.remove(entry, scope);
      setCancelTarget(undefined);
      await load();
    } catch (failure) {
      setCancelError(errorMessage(failure, "Не удалось удалить событие."));
    } finally {
      setCancelling(false);
    }
  }

  function handleSaved(savedMode: DiaryMode, savedDate: string, next?: DiaryEntry) {
    const original = form?.nextFrom;
    if (next) planNext(next);
    else setForm(null);
    selectDay(savedMode === "plan" && original ? original.date : savedDate);
    if (savedMode === "plan" && original) setSavedPlanDate(savedDate);
    void load();
  }

  return (
    <Screen safeTop>
      <View style={[styles.header, { backgroundColor: theme.tint }]}>
        <View style={styles.headerCopy}>
          <Eyebrow style={{ color: theme.onTint }}>Здоровье и уход</Eyebrow>
          <Display style={[styles.title, { color: theme.onTint }]}>Журнал здоровья</Display>
        </View>
        <Button
          title={due.length ? `Уведомления · ${due.length}` : "Уведомления"}
          variant="secondary"
          icon={Bell}
          disabled={!!form}
          accessibilityState={{ expanded: bellOpen }}
          onPress={() => setBellOpen((open) => !open)}
          style={styles.bell}
        />
      </View>

      {bellOpen ? (
        <Card>
          <Title>Пора выполнить</Title>
          {entries === null ? (
            <Caption>{error || "Загружаем напоминания…"}</Caption>
          ) : due.length ? due.map((entry) => (
            <Button
              key={entry.id}
              title={`${petsStore.byId(entry.pet)?.name ?? "Питомец"} · ${entry.title} · ${entry.automatic ? "авто · " : ""}${entry.date === today ? "сегодня" : shortDate.format(dateForDay(entry.date))} · ${timeOf(entry.timestamp)}`}
              icon={ChevronRight}
              variant="secondary"
              onPress={() => showReminder(entry)}
              style={styles.alignStart}
            />
          )) : <Body tone="muted">Пока нет дел, срок которых уже наступил.</Body>}
        </Card>
      ) : null}

      {error || petsStore.error ? (
        <Card>
          <Notice tone="error">{error || petsStore.error}</Notice>
          <Button title="Повторить" variant="secondary" onPress={() => { void load(); void petsStore.load(); }} style={styles.alignStart} />
        </Card>
      ) : null}

      {!petsStore.loaded || (entries === null && !error) ? (
        <ActivityIndicator color={theme.tint} />
      ) : !pet && !petsStore.error ? (
        <Card>
          <Title>Добавьте питомца</Title>
          <Body tone="muted">В его журнале можно сохранять записи о здоровье и планировать прививки, обработки и визиты к ветеринару.</Body>
          <Button title="Добавить питомца" onPress={() => router.push("/pet/new")} style={styles.alignStart} />
        </Card>
      ) : pet && entries !== null ? (
        <>
          {form ? (
            <DiaryEntryForm key={`${form.mode}-${form.pet}-${form.entry?.id ?? "new"}-${form.nextFrom?.timestamp ?? ""}`}
              options={{ ...form, targets: form.targets ?? [{ id: form.pet, name: petsStore.byId(form.pet)?.name ?? "Питомец" }] }}
              onCancel={() => setForm(null)} onSaved={handleSaved} />
          ) : (
            <>
              <View style={styles.controls}>
                <Choice label="Календарь" options={[{ value: "0", label: "Общий календарь" }, ...petsStore.pets.map((item) => ({ value: String(item.id), label: item.name }))]}
                  value={String(petId)} onChange={(value) => {
                    setPetId(Number(value));
                    setTargetIds(null);
                    setHighlight(undefined);
                    setSavedPlanDate(undefined);
                    setCancelTarget(undefined);
                    setCancelError("");
                  }} />
              </View>
              <View style={[styles.pages, !overview && wide && styles.pagesWide]}>
                <View style={!overview && wide ? styles.calendarWide : undefined}>
                  <DiaryCalendar month={month} day={day} today={today} expanded={overview}
                    eventMarkers={eventMarkers} eventPreviews={eventPreviews}
                    onMonth={selectMonth} onDay={selectDay} />
                </View>
                {!overview ? <Card style={styles.page}>
                  <View style={styles.pageHeader}>
                    <View style={styles.dayHeading}>
                      <Eyebrow>{allPets ? "Все питомцы" : day === today ? "Сегодня" : pet.name}</Eyebrow>
                      <Title style={styles.dateTitle}>{fullDate.format(dateForDay(day))}</Title>
                    </View>
                    <Button title="Закрыть события" variant="plain" onPress={() => setOverview(true)} />
                  </View>
                  {allPets ? <View style={{ gap: space.sm }}>
                    <Caption>Создать запись для:</Caption>
                    <View style={styles.dayActions}>
                      {petsStore.pets.map((item) => <Toggle key={item.id} label={item.name}
                        value={targetIds === null || targetIds.includes(item.id)} onChange={(checked) => {
                          const current = targetIds ?? petsStore.pets.map((target) => target.id);
                          setTargetIds(checked ? [...current, item.id] : current.filter((id) => id !== item.id));
                        }} />)}
                    </View>
                  </View> : null}
                  <View style={styles.dayActions}>
                    {day <= today ? <Button title="Записать выполненное" disabled={!selectedTargets.length} icon={Plus} onPress={() => openNew("history")} /> : null}
                    <Button title="Запланировать" icon={CalendarDays} variant={day <= today ? "secondary" : "primary"}
                      disabled={!selectedTargets.length} onPress={() => openNew("plan")} />
                  </View>
                  {savedPlanDate ? (
                    <Button title={`Открыть повтор · ${shortDate.format(dateForDay(savedPlanDate))}`}
                      variant="secondary" icon={ChevronRight} onPress={() => selectDay(savedPlanDate)} style={styles.alignStart} />
                  ) : null}
                  {dayEntries.length ? dayEntries.map((entry) => {
                    const repeat = readInterval(entry.recurrence_rule ?? "");
                    return (
                    <View key={`${entry.mode}-${entry.id}`} style={[
                      styles.entry,
                      { borderColor: allPets ? petColor(entry.pet) : theme.separator, borderWidth: allPets ? 2 : 1,
                        borderLeftWidth: 5, borderLeftColor: entry.color || (allPets ? petColor(entry.pet) : theme.separator) },
                      entry.mode === "plan" && highlight === entry.id && { backgroundColor: theme.accentSoft, borderColor: theme.ruleStrong },
                    ]}>
                      <View style={styles.entryHeading}>
                        {allPets ? <Emphasis style={{ color: petColor(entry.pet) }}>{petsStore.byId(entry.pet)?.name}</Emphasis> : null}
                        <DiaryMarker status={entry.mode === "history" ? "done" : entry.automatic ? "automatic" : "planned"}
                          color={entry.color} repeated={!!repeat || !!entry.series_id && entry.mode === "history"} />
                        <Caption>{kindLabel(entry.event_type)}</Caption>
                        <Caption tone={entry.mode === "history" ? "positive" : "default"}>
                          {entry.mode === "history" ? "Выполнено" : "Запланировано"}
                        </Caption>
                        {entry.automatic ? <Caption tone="warning">Автонапоминание</Caption> : null}
                        <Caption>{timeOf(entry.timestamp)}</Caption>
                        {entry.mode === "plan" && reminderIsDue(entry.timestamp, entry.recurrence_rule, clock) ? <Caption tone="danger">Просрочено</Caption> : null}
                      </View>
                      <Emphasis>{entry.title}</Emphasis>
                      {entry.feeding_plan ? <Caption>Из расписания питания</Caption> : null}
                      {repeat ? <Caption>{`Интервал повтора: ${intervalText(entry.recurrence_rule ?? "")}`}</Caption> : null}
                      {entry.valid_until ? (
                        <Caption tone={entry.date > entry.valid_until ? "warning" : "muted"}>
                          {`Предыдущая прививка действует до ${shortDate.format(dateForDay(entry.valid_until))}`}
                          {entry.date > entry.valid_until ? " Визит запланирован позже." : ""}
                        </Caption>
                      ) : null}
                      {entry.description ? <Body tone="muted">{entry.description}</Body> : null}
                      <View style={styles.entryActions}>
                        {entry.mode === "plan" ? (
                          <Button title="Отметить выполненным" variant="secondary" icon={Check}
                            onPress={() => setForm({ mode: "history", pet: entry.pet, date: today, complete: entry })} />
                        ) : (
                          <Button title="Назначить снова" variant="secondary" icon={Bell}
                            onPress={() => planNext(entry)} />
                        )}
                      </View>
                      <Collapsible title="Ещё">
                        <View style={styles.entryActions}>
                          {entry.feeding_plan ? (
                            <Button title="Изменить расписание питания" variant="plain" icon={Pencil}
                              onPress={() => router.push({ pathname: "/feeding", params: { pet: String(entry.pet) } })} />
                          ) : entry.preparation_for ? (
                          <Button title="К записи о прививке" variant="plain" icon={ChevronRight}
                            onPress={() => {
                              const parent = entries.find((item) => item.mode === "plan" && item.id === entry.preparation_for);
                              if (parent) showReminder(parent);
                            }} />
                          ) : (
                          <Button title="Изменить" variant="plain" icon={Pencil}
                            onPress={() => setForm({ mode: entry.mode, pet: entry.pet, date: entry.date, entry })} />
                          )}
                          {cancelTarget !== `${entry.mode}-${entry.id}` ? (
                            <Button title={entry.mode === "plan" ? "Отменить событие" : "Удалить запись"} variant="destructive" disabled={cancelling}
                              onPress={() => { setCancelTarget(`${entry.mode}-${entry.id}`); setCancelError(""); }} />
                          ) : null}
                        </View>
                        {cancelTarget === `${entry.mode}-${entry.id}` ? (
                          <>
                            <Body>{repeat || entry.series_id && entry.mode === "history" ? "Удалить только это событие или также будущие повторы?" : "Удалить это событие?"}</Body>
                            {repeat || entry.series_id && entry.mode === "history" ? <Caption>Предыдущие записи останутся в истории.</Caption> : null}
                            {cancelError ? <Notice tone="error">{cancelError}</Notice> : null}
                            <View style={styles.entryActions}>
                              <Button title={repeat || entry.series_id && entry.mode === "history" ? "Только это событие" : "Удалить событие"} variant="destructive" loading={cancelling}
                                onPress={() => void cancelEntry(entry, "occurrence")} />
                              {repeat || entry.series_id && entry.mode === "history" ? (
                                <Button title="Это и будущие повторы" variant="destructive" disabled={cancelling}
                                  onPress={() => void cancelEntry(entry, "future")} />
                              ) : null}
                              <Button title="Оставить событие" variant="plain" disabled={cancelling}
                                onPress={() => setCancelTarget(undefined)} />
                            </View>
                          </>
                        ) : null}
                      </Collapsible>
                    </View>
                    );
                  }) : <Body tone="muted">На эту дату пока нет записей.</Body>}
                </Card> : null}
              </View>
            </>
          )}
        </>
      ) : null}
    </Screen>
  );
});

const styles = StyleSheet.create({
  header: { borderRadius: radius.lg, padding: space.xxl, flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: space.md },
  headerCopy: { flexShrink: 1, gap: space.xs },
  title: { fontSize: 38, lineHeight: 44 },
  bell: { alignSelf: "flex-start" },
  alignStart: { alignSelf: "flex-start" },
  controls: { flexDirection: "row", flexWrap: "wrap", gap: space.xl, justifyContent: "space-between" },
  pages: { gap: space.lg },
  pagesWide: { flexDirection: "row", alignItems: "flex-start" },
  calendarWide: { flexBasis: 308, maxWidth: 340, flexGrow: 1 },
  page: { minHeight: 190, flex: 1, minWidth: 0 },
  pageHeader: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: space.md },
  dayHeading: { gap: space.xs, flexShrink: 1 },
  dayActions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  dateTitle: { textTransform: "capitalize" },
  entry: { borderWidth: 1, borderRadius: radius.md, padding: space.md, gap: space.xs },
  entryHeading: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm },
  entryActions: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.xs, marginTop: space.xs },
});
