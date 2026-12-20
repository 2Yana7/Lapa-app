import { useState } from "react";
import { StyleSheet, View } from "react-native";

import { DiaryDateField } from "@/components/health/DiaryDateField";
import { DiaryTimeField } from "@/components/health/DiaryTimeField";
import { DiaryColorField } from "@/components/health/DiaryColorField";
import { DiaryKindField } from "@/components/health/DiaryKindField";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Choice } from "@/components/ui/Choice";
import { Collapsible } from "@/components/ui/Collapsible";
import { Notice } from "@/components/ui/Notice";
import { Body, Caption, Title } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { Toggle } from "@/components/ui/Toggle";
import { space } from "@/constants/tokens";
import {
  dateForDay, dayKey, daysBefore, diaryTimestamp, healthApi, healthKinds, kindLabel,
  intervalText, parseRepeatInput, readInterval, repeatDay, timeOf, type DiaryEntry, type DiaryMode,
} from "@/lib/health-diary";
import { errorMessage } from "@/lib/api-client";

export type DiaryFormOptions = {
  mode: DiaryMode;
  date: string;
  pet: number;
  targets?: Array<{ id: number; name: string }>;
  entry?: DiaryEntry;
  nextFrom?: DiaryEntry;
  complete?: DiaryEntry;
};

const repeatOptions = [
  { value: "6", label: "Через 6 месяцев" },
  { value: "12", label: "Через год" },
  { value: "36", label: "Через 3 года" },
  { value: "manual", label: "Своя дата" },
] as const;
type RepeatOption = typeof repeatOptions[number]["value"];
const shortDate = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric" });

export function DiaryEntryForm({ options, onCancel, onSaved }: {
  options: DiaryFormOptions;
  onCancel: () => void;
  onSaved: (mode: DiaryMode, date: string, next?: DiaryEntry) => void;
}) {
  const { mode, entry, nextFrom, complete } = options;
  const source = entry ?? nextFrom;
  const [date, setDate] = useState(options.date);
  const [kind, setKind] = useState<DiaryEntry["event_type"]>(source?.event_type ?? "other");
  const [title, setTitle] = useState(source?.title ?? "");
  const [description, setDescription] = useState(source?.description ?? "");
  const oldRule = readInterval(entry?.recurrence_rule ?? "");
  const [repeats, setRepeats] = useState(oldRule !== null);
  const [repeatInput, setRepeatInput] = useState(intervalText(entry?.recurrence_rule ?? ""));
  const [color, setColor] = useState(source?.color ?? "");
  const [time, setTime] = useState(() => timeOf(source?.timestamp ?? new Date()));
  const [interval, setInterval] = useState<RepeatOption>("manual");
  const [planAfterSave, setPlanAfterSave] = useState(false);
  const [validUntil, setValidUntil] = useState(entry?.valid_until ?? "");
  const [rabiesChoice, setRabiesChoice] = useState<boolean | null>(
    source?.mode === "plan" ? source.is_rabies : source?.metadata?.is_rabies ?? (source?.is_rabies ? true : null),
  );
  const [preparationEnabled, setPreparationEnabled] = useState(!entry || entry.preparation_days !== null);
  const [preparationDays, setPreparationDays] = useState(String(entry?.preparation_days ?? 14));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [calendar, setCalendar] = useState<"date" | "validity" | null>(nextFrom ? "date" : null);
  const today = dayKey(new Date());
  const vaccination = kind === "vaccination";
  const rabies = vaccination && (rabiesChoice ?? /бешен|rabies/i.test(title));
  const recurrence = repeats ? parseRepeatInput(repeatInput) : "";
  const schedulesReminder = mode === "plan" || (!entry && recurrence !== "");
  const needsPreparation = schedulesReminder && rabies && preparationEnabled;
  const offset = Number(preparationDays);
  const validOffset = /^\d+$/.test(preparationDays) && offset >= 1 && offset <= 365;
  const repeatVaccine = !complete && nextFrom?.event_type === "vaccination";

  async function save() {
    if (saving) return;
    if (!date || (mode === "history" && date > today)) {
      setError(mode === "history" ? "Выберите сегодняшнюю или прошедшую дату." : "Выберите дату напоминания.");
      return;
    }
    if (needsPreparation && !validOffset) {
      setError("Укажите целое число дней от 1 до 365.");
      return;
    }
    if (repeats && !recurrence) {
      setError("Укажите интервал с единицей: например 30 мин, 1 ч 30 мин, 2 дня или 1 год. Месяцы и годы укажите отдельно.");
      return;
    }
    if (color && !/^#[0-9a-f]{6}$/i.test(color)) {
      setError("Выберите цвет из палитры или введите код вида #8064B2.");
      return;
    }
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time.trim())) {
      setError("Укажите время в формате ЧЧ:ММ, например 09:30.");
      return;
    }

    setSaving(true);
    setError("");
    try {
      const timeChanged = !entry || time.trim() !== timeOf(entry.timestamp);
      const timestamp = entry?.date === date && !timeChanged
        ? entry.timestamp
        : diaryTimestamp(date, mode, time.trim());
      if (mode === "history" && Date.parse(timestamp) > Date.now()) {
        setError("Время выполненного события не может быть в будущем.");
        setSaving(false);
        return;
      }
      if (complete) {
        await healthApi.complete(complete.id, timestamp);
      } else {
        const label = title.trim() || (rabies ? "Прививка от бешенства" : kindLabel(kind));
        const fields = { pet: options.pet, event_type: kind, title: label, description: description.trim(), color };
        await healthApi.save(mode, fields, timestamp, {
          is_rabies: rabies,
          valid_until: vaccination && validUntil ? validUntil : null,
          preparation_days: needsPreparation ? offset : null,
        }, recurrence ?? "", entry, options.targets?.map((target) => target.id));
        if (planAfterSave && vaccination && !repeats) {
          onSaved(mode, date, {
            ...fields, id: entry?.id ?? 0, timestamp, date, mode,
            is_rabies: rabies, valid_until: null, preparation_days: null, automatic: false,
          });
          return;
        }
      }
      onSaved(mode, date);
    } catch (failure) {
      setError(errorMessage(failure, "Не удалось сохранить запись."));
      setSaving(false);
    }
  }

  return (
    <Card>
      <Title>{complete ? "Отметить выполненным" : entry ? "Изменить запись" : repeatVaccine ? "Запланировать повтор прививки" : mode === "plan" ? "Запланировать событие" : "Записать выполненное"}</Title>
      <Body>{`Для: ${options.targets?.map((target) => target.name).join(", ") ?? "выбранного питомца"}`}</Body>
      {complete ? <Body>{complete.title}</Body> : (
        <DiaryKindField value={kind} onChange={setKind} disabled={saving} />
      )}
      {repeatVaccine ? (
        <Body>{`Прививка сделана ${shortDate.format(dateForDay(nextFrom.date))}`}</Body>
      ) : null}
      <View style={styles.dateTime}>
      <View style={styles.dateColumn}>
      <DiaryDateField compact
        label={mode === "plan" && vaccination ? "Дата визита" : mode === "plan" ? "Запланировано на" : "Когда это было"}
        value={date}
        today={today}
        latestDay={mode === "history" ? today : undefined}
        disabled={saving}
        open={calendar === "date"}
        onToggle={() => setCalendar(calendar === "date" ? null : "date")}
        onChange={(value) => {
          if (saving) return;
          setDate(value);
          if (repeatVaccine) setInterval("manual");
          setCalendar(null);
        }}
      />
      </View>
      <View style={styles.timeColumn}>
      <DiaryTimeField value={time} onChange={setTime} disabled={saving} />
      </View>
      </View>
      {repeatVaccine ? (
        <Collapsible title="Выбрать по интервалу">
          <Choice label="Быстрый выбор даты визита" options={repeatOptions} value={interval} onChange={(value) => {
            if (saving) return;
            setInterval(value);
            if (value === "manual") {
              setCalendar("date");
            } else {
              const target = repeatDay(nextFrom.date, Number(value));
              setDate(target);
              setValidUntil(target);
              setCalendar(null);
            }
          }} />
        </Collapsible>
      ) : null}
      {complete ? null : (
        <>
          <TextField label="Название (необязательно)" value={title} onChangeText={setTitle} maxLength={200} editable={!saving} />
          <TextField label="Заметка (необязательно)" value={description} onChangeText={setDescription} maxLength={2000} multiline editable={!saving} />
          <Collapsible title="Дополнительно" initiallyOpen={!!oldRule}
            subtitle={repeats ? (repeatInput ? `Повтор: ${repeatInput}` : "Укажите интервал повтора") : vaccination ? "Цвет, повтор и настройки прививки" : "Цвет и повтор"}>
          <DiaryColorField value={color} onChange={setColor} disabled={saving} />
          {vaccination ? (
            <Choice label="Прививка от бешенства" options={[{ value: "yes", label: "Да" }, { value: "no", label: "Нет" }]}
              value={rabies ? "yes" : "no"} onChange={(value) => { if (!saving) setRabiesChoice(value === "yes"); }} />
          ) : null}
          {mode === "plan" || !entry ? (
            <Toggle label="Повторять событие" value={repeats}
              onChange={(value) => { if (!saving) setRepeats(value); }} />
          ) : null}
          {repeats ? (
            <>
              <TextField label="Какой интервал повторов?" value={repeatInput} onChangeText={setRepeatInput}
                placeholder="Например, 1 день 2 часа 15 минут" maxLength={100} editable={!saving}
                hint="Можно до минуты: 30 мин, 1 ч 30 мин, 2 дня. Для календарного повтора: 1 месяц или 1 год." />
            </>
          ) : null}
          {recurrence ? (
            <Caption>После выполнения или пропуска появится следующая запись по расписанию. Всплывающие уведомления каждую минуту не отправляются.</Caption>
          ) : null}
          {mode === "history" && vaccination && !repeats ? (
            <Toggle label="После сохранения выбрать дату следующей прививки" value={planAfterSave}
              onChange={(value) => { if (!saving) setPlanAfterSave(value); }} />
          ) : null}
          {mode === "plan" && vaccination ? (
            <>
              <DiaryDateField label="Срок действия предыдущей прививки" value={validUntil} today={today}
                disabled={saving} open={calendar === "validity"}
                onToggle={() => setCalendar(calendar === "validity" ? null : "validity")}
                onChange={(value) => {
                  if (saving) return;
                  setValidUntil(value);
                  setCalendar(null);
                }} />
              {validUntil ? (
                <Button title="Убрать дату окончания" variant="plain" disabled={saving} onPress={() => setValidUntil("")} style={styles.alignStart} />
              ) : null}
              {validUntil && date > validUntil ? <Caption tone="warning">Дата визита позже указанного срока действия.</Caption> : null}
            </>
          ) : null}
          {schedulesReminder && rabies ? (
            <>
              <Choice label="Автонапоминание об обработке от паразитов"
                options={[{ value: "on", label: "Добавить" }, { value: "off", label: "Выключить" }]}
                value={preparationEnabled ? "on" : "off"}
                onChange={(value) => { if (!saving) setPreparationEnabled(value === "on"); }} />
              {preparationEnabled ? (
                <>
                  <TextField label="За сколько дней до визита" value={preparationDays} onChangeText={setPreparationDays}
                    keyboardType="number-pad" maxLength={3} editable={!saving} />
                  {mode === "plan" && date && validOffset ? <Caption>{`Автонапоминание на ${shortDate.format(dateForDay(daysBefore(date, offset)))}`}</Caption> : null}
                </>
              ) : null}
            </>
          ) : null}
          </Collapsible>
        </>
      )}
      {error ? <Notice tone="error">{error}</Notice> : null}
      <View style={styles.actions}>
        <Button title={complete ? "Сохранить выполнение" : mode === "plan" ? "Сохранить план" : "Сохранить в истории"} loading={saving} onPress={() => void save()} />
        <Button title="Отмена" variant="plain" disabled={saving} onPress={onCancel} />
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  dateTime: { flexDirection: "row", flexWrap: "wrap", alignItems: "flex-start", gap: space.md },
  dateColumn: { flex: 1, minWidth: 150 },
  timeColumn: { width: 120 },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  alignStart: { alignSelf: "flex-start" },
});
