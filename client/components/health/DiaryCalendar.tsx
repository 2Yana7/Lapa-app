import { useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { ChevronDown, ChevronRight } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Body, Caption, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { dateForDay, dayKey } from "@/lib/health-diary";
import { useTheme } from "@/lib/theme";
import type { DiaryMark } from "./DiaryMarker";
import { countDayStatuses } from "@/lib/diary-day-status";

const weekdayNames = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
const monthFormat = new Intl.DateTimeFormat("ru-RU", { month: "long" });
const months = Array.from({ length: 12 }, (_, index) => ({
  value: index, label: monthFormat.format(new Date(2020, index, 1)),
}));
const dateFormat = new Intl.DateTimeFormat("ru-RU", { dateStyle: "full" });
const noDays: ReadonlySet<string> = new Set();

type Props = {
  month: Date;
  day: string;
  today: string;
  historyDays?: ReadonlySet<string>;
  planDays?: ReadonlySet<string>;
  automaticDays?: ReadonlySet<string>;
  eventMarkers?: ReadonlyMap<string, DiaryMark[]>;
  expanded?: boolean;
  eventPreviews?: ReadonlyMap<string, ReadonlyArray<{ title: string; time: string }>>;
  latestDay?: string;
  onMonth: (month: Date) => void;
  onDay: (day: string) => void;
};

export function DiaryCalendar({
  month, day, today, historyDays = noDays, planDays = noDays, automaticDays = noDays,
  eventMarkers, latestDay, onMonth, onDay, expanded = false, eventPreviews,
}: Props) {
  const theme = useTheme();
  const [picker, setPicker] = useState<"month" | "year" | null>(null);
  const year = month.getFullYear();
  const monthNumber = month.getMonth();
  const offset = (new Date(year, monthNumber, 1).getDay() + 6) % 7;
  const total = new Date(year, monthNumber + 1, 0).getDate();
  const weeks = Math.ceil((offset + total) / 7);
  const currentYear = dateForDay(today).getFullYear();
  const endYear = Math.max(currentYear + 12, year);
  const startYear = Math.min(currentYear - 60, year);
  const years = Array.from({ length: endYear - startYear + 1 }, (_, index) => ({
    value: endYear - index, label: String(endYear - index),
  }));

  function moveMonth(delta: number) {
    onMonth(new Date(year, monthNumber + delta, 1));
  }

  return (
    <Card style={[styles.card, expanded && styles.expandedCard]}>
      <View style={styles.top}>
        <View style={styles.selectors}>
          {([
            { type: "month", label: "Месяц", value: monthFormat.format(month) },
            { type: "year", label: "Год", value: String(year) },
          ] as const).map(({ type, label, value }) => (
            <Pressable key={type} accessibilityRole="button" accessibilityLabel={`${label}, ${value}`}
              accessibilityState={{ expanded: picker === type }} onPress={() => setPicker(type)}
              style={[styles.select, { backgroundColor: theme.cardMuted }]}>
              <Body style={styles.monthTitle}>{value}</Body>
              <ChevronDown size={14} color={theme.secondaryText} />
            </Pressable>
          ))}
        </View>
        <View style={styles.arrows}>
          {[-1, 1].map((delta) => (
            <Pressable
              key={delta}
              accessibilityRole="button"
              accessibilityLabel={delta < 0 ? "Предыдущий месяц" : "Следующий месяц"}
              onPress={() => moveMonth(delta)}
              style={({ pressed }) => [styles.arrow, { backgroundColor: theme.cardMuted, opacity: pressed ? 0.65 : 1 }]}
            >
              <View style={delta < 0 ? styles.reverse : undefined}>
                <ChevronRight size={18} color={theme.text} />
              </View>
            </Pressable>
          ))}
        </View>
      </View>
      <View style={styles.week}>
        {weekdayNames.map((name) => <Caption key={name} style={styles.weekday}>{name}</Caption>)}
      </View>
      {Array.from({ length: weeks }, (_, week) => (
        <View key={week} style={styles.week}>
          {weekdayNames.map((name, index) => {
            const number = week * 7 + index - offset + 1;
            if (number < 1 || number > total) return <View key={name} style={styles.daySlot} />;

            const key = dayKey(new Date(year, monthNumber, number));
            const selected = key === day;
            const done = historyDays.has(key);
            const planned = planDays.has(key);
            const automated = automaticDays.has(key);
            const disabled = latestDay !== undefined && key > latestDay;
            const markers = [
              done && { label: "выполнено", color: theme.positive, outline: false },
              planned && { label: "запланировано", color: theme.tint, outline: false },
              automated && { label: "автонапоминание", color: theme.warning, outline: true },
            ].filter((item) => item !== false);
            const marks: DiaryMark[] = eventMarkers?.get(key) ?? [
              ...(done ? [{ status: "done" as const }] : []),
              ...(planned ? [{ status: "planned" as const }] : []),
              ...(automated ? [{ status: "automatic" as const }] : []),
            ];
            const labels: string[] = [...new Set(marks.map((mark) => mark.status === "done" ? "выполнено" : mark.status === "automatic" ? "автонапоминание" : "запланировано"))];
            const counts = countDayStatuses(marks);
            const counters = [
              { key: "done", count: counts.done, symbol: "✓", label: "выполнено", color: theme.positive, background: theme.positiveSoft },
              { key: "planned", count: counts.planned, symbol: "●", label: "запланировано", color: theme.text, background: theme.cardMuted },
              { key: "overdue", count: counts.overdue, symbol: "!", label: "просрочено", color: theme.destructive, background: theme.destructiveSoft },
            ].filter((counter) => counter.count > 0);
            const countLabels = counters.map((counter) => `${counter.label}: ${counter.count}`);
            if (marks.some((mark) => mark.repeated)) labels.push("есть повторяющиеся события");
            return (
              <View key={name} style={[styles.daySlot, expanded && styles.expandedSlot]}>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={[dateFormat.format(dateForDay(key)), ...countLabels, ...labels].join(", ")}
                  accessibilityState={{ selected, disabled }}
                  disabled={disabled}
                  onPress={() => onDay(key)}
                  style={({ pressed }) => [
                    styles.day,
                    expanded && styles.expandedDay,
                    { backgroundColor: selected ? (expanded ? theme.accentSoft : theme.tint) : pressed ? theme.cardMuted : "transparent" },
                    key === today && !selected && { borderColor: theme.ruleStrong, borderWidth: 1 },
                    disabled && styles.disabled,
                  ]}
                >
                  <Text numberOfLines={1} style={{ fontFamily: theme.fonts.body, fontSize: 15, lineHeight: 20, color: selected && !expanded ? theme.onTint : theme.text }}>{number}</Text>
                  {counters.length ? <View style={[styles.counters, expanded && styles.expandedCounters]}>
                    {counters.map((counter) => <View key={counter.key} accessibilityLabel={`${counter.label}: ${counter.count}`}
                      style={[styles.counter, { backgroundColor: counter.background }]}>
                      <Text numberOfLines={1} style={{ fontFamily: theme.fonts.bodyStrong, fontSize: 11, lineHeight: 15, color: counter.color }}>
                        {`${counter.symbol}${counter.count > 99 ? "99+" : counter.count}`}
                      </Text>
                    </View>)}
                  </View> : null}
                  {expanded ? <View style={styles.previews}>
                    {(eventPreviews?.get(key) ?? []).slice(0, 2).map((event, index) => (
                      <View key={index} style={[styles.preview, { borderLeftColor: marks[index]?.color || theme.ruleStrong, backgroundColor: theme.card }]}>
                        <Text numberOfLines={1} style={{ fontFamily: theme.fonts.body, fontSize: 12, lineHeight: 17, color: theme.text }}>
                          {event.time} · {event.title}
                        </Text>
                      </View>
                    ))}
                    {marks.length > 2 ? <Text numberOfLines={1} style={{ fontFamily: theme.fonts.body, fontSize: 12, lineHeight: 17, color: theme.secondaryText }}>{`Ещё ${marks.length - 2}`}</Text> : null}
                  </View> : null}
                </Pressable>
              </View>
            );
          })}
        </View>
      ))}
      <Button title="Сегодня" variant="plain" onPress={() => onDay(today)} style={styles.today} />
      {historyDays.size || planDays.size || automaticDays.size || eventMarkers?.size ? (
        <View style={styles.legend}>
          <Caption tone="positive">✓ Выполнено</Caption>
          <Caption tone="default">● Запланировано</Caption>
          <Caption tone="danger">! Просрочено</Caption>
          <Caption>Числа — количество событий на эту дату.</Caption>
        </View>
      ) : null}
      {picker ? (
        <Modal visible transparent animationType="fade" onRequestClose={() => setPicker(null)}>
          <View style={[styles.overlay, { backgroundColor: theme.scrim }]}>
            <Card style={styles.dropdown}>
              <Title>{picker === "month" ? "Выбрать месяц" : "Выбрать год"}</Title>
              <ScrollView style={styles.options}>
                {(picker === "month" ? months : years).map((option) => (
                  <Button key={option.value} title={option.label}
                    variant={option.value === (picker === "month" ? monthNumber : year) ? "secondary" : "plain"}
                    onPress={() => {
                      onMonth(picker === "month" ? new Date(year, option.value, 1) : new Date(option.value, monthNumber, 1));
                      setPicker(null);
                    }} />
                ))}
              </ScrollView>
              <Button title="Закрыть" variant="plain" onPress={() => setPicker(null)} />
            </Card>
          </View>
        </Modal>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { gap: space.sm, width: "100%", maxWidth: 380, alignSelf: "center" },
  expandedCard: { maxWidth: "100%", gap: space.xs },
  expandedSlot: { alignItems: "stretch", padding: 2 },
  expandedDay: { maxWidth: "100%", height: 145, alignItems: "stretch", justifyContent: "flex-start", padding: 7, borderWidth: 1, borderColor: "rgba(8,11,50,0.10)" },
  previews: { gap: 3, marginTop: 5, overflow: "hidden" },
  preview: { borderLeftWidth: 3, borderRadius: 4, paddingHorizontal: 4, paddingVertical: 2 },
  top: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.sm },
  selectors: { flexDirection: "row", flexWrap: "wrap", flex: 1, gap: space.xs },
  select: { flexDirection: "row", gap: space.xs, alignItems: "center", borderRadius: radius.sm, padding: space.xs, paddingHorizontal: space.sm },
  monthTitle: { textTransform: "capitalize" },
  arrows: { flexDirection: "row", gap: space.xs },
  arrow: { height: 36, width: 36, borderRadius: radius.pill, alignItems: "center", justifyContent: "center" },
  reverse: { transform: [{ rotate: "180deg" }] },
  week: { flexDirection: "row", alignItems: "center" },
  weekday: { flex: 1, textAlign: "center" },
  daySlot: { flex: 1, minWidth: 0, alignItems: "center" },
  day: { width: "100%", maxWidth: 44, height: 78, overflow: "hidden", paddingTop: 5, justifyContent: "flex-start", alignItems: "center", borderRadius: radius.sm },
  counters: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 2, marginTop: 3, width: "100%" },
  expandedCounters: { justifyContent: "flex-start" },
  counter: { borderRadius: 4, paddingHorizontal: 2, minWidth: 18, alignItems: "center" },
  dots: { position: "absolute", bottom: 2, height: 19, maxWidth: 38, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 2 },
  dot: { width: 5, height: 5, borderRadius: radius.pill },
  disabled: { opacity: 0.35 },
  legend: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  overlay: { flex: 1, alignItems: "center", justifyContent: "center", padding: space.lg },
  dropdown: { width: "100%", maxWidth: 340, maxHeight: "78%" },
  options: { flexGrow: 0 },
  today: { alignSelf: "flex-start" },
});
