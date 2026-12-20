import { useState } from "react";
import { Modal, ScrollView, View } from "react-native";
import { Button } from "./Button";
import { Card } from "./Card";
import { Caption } from "./Text";
import { useTheme } from "@/lib/theme";

export type SelectFieldProps = { label: string; value: string; options: Array<{ value: string; label: string }>; onChange: (value: string) => void; disabled?: boolean };

export function SelectField({ label, value, options, onChange, disabled }: SelectFieldProps) {
  const [open, setOpen] = useState(false);
  const theme = useTheme();
  return <View style={{ gap: 8 }}>
    <Caption>{label}</Caption>
    <Button title={options.find((option) => option.value === value)?.label ?? "Выбрать"} variant="secondary" disabled={disabled} onPress={() => setOpen(true)} />
    <Modal visible={open} transparent onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, justifyContent: "center", padding: 20, backgroundColor: theme.scrim }}>
        <Card style={{ maxHeight: "85%" }}>
          <ScrollView>{options.map((option) => <Button key={option.value} title={option.label} variant={value === option.value ? "secondary" : "plain"}
            onPress={() => { onChange(option.value); setOpen(false); }} />)}</ScrollView>
          <Button title="Закрыть" variant="plain" onPress={() => setOpen(false)} />
        </Card>
      </View>
    </Modal>
  </View>;
}
