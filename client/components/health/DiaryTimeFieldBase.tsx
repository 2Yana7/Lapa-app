import { useRef, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { ChevronDown } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Caption, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

export type TimeFieldProps = {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  onBlur?: () => void;
};

const hours = Array.from({ length: 24 }, (_, index) => String(index).padStart(2, "0"));
const minutes = Array.from({ length: 60 }, (_, index) => String(index).padStart(2, "0"));
const rowHeight = 42;

export function DiaryTimeField({ value, onChange, disabled, onBlur }: TimeFieldProps) {
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  const [hour, setHour] = useState("08");
  const [minute, setMinute] = useState("00");

  function showPicker() {
    const valid = /^([01]\d|2[0-3]):[0-5]\d$/.test(value);
    const parts = valid ? value.split(":") : ["08", "00"];
    setHour(parts[0]);
    setMinute(parts[1]);
    setOpen(true);
  }

  function apply() {
    onChange(`${hour}:${minute}`);
    setOpen(false);
    onBlur?.();
  }

  return <View style={styles.field}>
    <Caption>Время</Caption>
    <Button title={value || "Выбрать время"} variant="secondary" icon={ChevronDown}
      accessibilityLabel={`Время, ${value || "не выбрано"}`} accessibilityState={{ expanded: open }}
      disabled={disabled} onPress={showPicker} style={styles.control} />
    {open ? <Modal visible transparent animationType="fade" onRequestClose={() => setOpen(false)}>
      <View style={[styles.overlay, { backgroundColor: theme.scrim }]}>
        <Card style={styles.picker}>
          <Title>Выбрать время</Title>
          <View style={[styles.preview, { backgroundColor: theme.accentSoft }]}>
            <Text style={{ fontFamily: theme.fonts.body, fontSize: 34, lineHeight: 44, color: theme.text }}>{hour}:{minute}</Text>
          </View>
          <View style={styles.columns}>
            <TimeColumn label="Часы" values={hours} value={hour} onChange={setHour} />
            <TimeColumn label="Минуты" values={minutes} value={minute} onChange={setMinute} />
          </View>
          <View style={styles.actions}>
            <Button title="Отмена" variant="plain" onPress={() => setOpen(false)} />
            <Button title="Готово" onPress={apply} />
          </View>
        </Card>
      </View>
    </Modal> : null}
  </View>;
}

function TimeColumn({ label, values, value, onChange }: {
  label: string; values: string[]; value: string; onChange: (value: string) => void;
}) {
  const theme = useTheme();
  const scroll = useRef<ScrollView>(null);
  const initialIndex = useRef(Math.max(0, values.indexOf(value) - 2));

  return <View style={styles.column}>
    <Caption style={styles.columnLabel}>{label}</Caption>
    <ScrollView ref={scroll} style={[styles.options, { backgroundColor: theme.cardMuted }]}
      onLayout={() => scroll.current?.scrollTo({ y: initialIndex.current * rowHeight, animated: false })}>
      {values.map((option) => <Pressable key={option} accessibilityRole="radio"
        accessibilityLabel={`${label}: ${option}`} accessibilityState={{ checked: option === value }} aria-checked={option === value}
        onPress={() => onChange(option)} style={({ pressed }) => [styles.option,
          { backgroundColor: option === value ? theme.accentSoft : "transparent", opacity: pressed ? 0.65 : 1 }]}>
        <Text style={{ fontFamily: option === value ? theme.fonts.bodyStrong : theme.fonts.body,
          fontSize: 18, lineHeight: 24, color: option === value ? theme.text : theme.secondaryText }}>{option}</Text>
      </Pressable>)}
    </ScrollView>
  </View>;
}

const styles = StyleSheet.create({
  field: { gap: space.sm, minWidth: 0 },
  control: { alignSelf: "flex-start", minWidth: 104, paddingHorizontal: space.md },
  overlay: { flex: 1, alignItems: "center", justifyContent: "center", padding: space.lg },
  picker: { width: "100%", maxWidth: 340, maxHeight: "90%", gap: space.lg },
  preview: { borderRadius: radius.md, alignItems: "center", paddingVertical: space.sm },
  columns: { flexDirection: "row", gap: space.md },
  column: { flex: 1, minWidth: 0, gap: space.sm },
  columnLabel: { textAlign: "center" },
  options: { height: rowHeight * 5, flexGrow: 0, borderRadius: radius.md },
  option: { height: rowHeight, borderRadius: radius.sm, alignItems: "center", justifyContent: "center" },
  actions: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: space.sm },
});
