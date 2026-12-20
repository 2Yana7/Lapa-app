import { useState } from "react";
import { Modal, ScrollView, StyleSheet, View } from "react-native";

import { CalendarDays, ChevronDown } from "@/components/icons";
import { DiaryCalendar } from "@/components/health/DiaryCalendar";
import { Button } from "@/components/ui/Button";
import { Caption } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { dateForDay } from "@/lib/health-diary";
import { useTheme } from "@/lib/theme";
import type { DiaryMark } from "./DiaryMarker";

const displayDate = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric" });

export function DiaryDateField({ label, value, today, latestDay, open, disabled, onToggle, onChange, compact, eventMarkers }: {
  label: string;
  value: string;
  today: string;
  latestDay?: string;
  open: boolean;
  disabled: boolean;
  onToggle: () => void;
  onChange: (value: string) => void;
  compact?: boolean;
  eventMarkers?: ReadonlyMap<string, DiaryMark[]>;
}) {
  const theme = useTheme();
  const [month, setMonth] = useState(() => dateForDay(value || today));
  const caption = value ? (compact ? new Intl.DateTimeFormat("ru-RU").format(dateForDay(value)) : displayDate.format(dateForDay(value))) : "Выбрать дату";

  return (
    <View style={styles.field}>
      <Caption>{label}</Caption>
      <Button title={caption} icon={open ? ChevronDown : CalendarDays} variant="secondary"
        disabled={disabled} accessibilityLabel={`${label}, ${caption}`} accessibilityState={{ expanded: open }}
        style={styles.control} onPress={() => {
          if (!open) setMonth(dateForDay(value || today));
          onToggle();
        }} />
      {open ? (
        <Modal visible transparent animationType="fade" onRequestClose={onToggle}>
          <View style={[styles.overlay, { backgroundColor: theme.scrim }]}>
            <View style={[styles.popup, { backgroundColor: theme.card }]}>
              <ScrollView>
                <DiaryCalendar month={month} day={value} today={today} latestDay={latestDay}
                  eventMarkers={eventMarkers} onMonth={setMonth} onDay={onChange} />
              </ScrollView>
              <Button title="Закрыть календарь" variant="plain" onPress={onToggle} />
            </View>
          </View>
        </Modal>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: space.xs },
  control: { alignSelf: "flex-start" },
  overlay: { flex: 1, alignItems: "center", justifyContent: "center", padding: space.lg },
  popup: { width: "100%", maxWidth: 400, maxHeight: "90%", borderRadius: 26, overflow: "hidden" },
});
