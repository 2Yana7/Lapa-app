import { useState } from "react";
import { Modal, View } from "react-native";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Caption } from "@/components/ui/Text";
import { healthKinds, kindLabel, type DiaryEntry } from "@/lib/health-diary";
import { useTheme } from "@/lib/theme";

export function DiaryKindField({ value, onChange, disabled }: {
  value: DiaryEntry["event_type"]; onChange: (value: DiaryEntry["event_type"]) => void; disabled: boolean;
}) {
  const [open, setOpen] = useState(false);
  const theme = useTheme();
  return <View style={{ gap: 8 }}>
    <Caption>Тип события</Caption>
    <Button title={kindLabel(value)} variant="secondary" disabled={disabled} onPress={() => setOpen(true)} />
    <Modal visible={open} transparent onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, justifyContent: "center", padding: 20, backgroundColor: theme.scrim }}>
        <Card>
          {healthKinds.map((kind) => <Button key={kind.value} title={kind.label} variant={kind.value === value ? "secondary" : "plain"}
            onPress={() => { onChange(kind.value); setOpen(false); }} />)}
          <Button title="Закрыть" variant="plain" onPress={() => setOpen(false)} />
        </Card>
      </View>
    </Modal>
  </View>;
}
