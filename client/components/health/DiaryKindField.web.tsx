import { View } from "react-native";
import { Caption } from "@/components/ui/Text";
import { ChevronDown } from "@/components/icons";
import { healthKinds, type DiaryEntry } from "@/lib/health-diary";
import { useTheme } from "@/lib/theme";

export type KindProps = { value: DiaryEntry["event_type"]; onChange: (value: DiaryEntry["event_type"]) => void; disabled: boolean };

export function DiaryKindField({ value, onChange, disabled }: KindProps) {
  const theme = useTheme();
  return <View style={{ gap: 8 }}>
    <Caption>Тип события</Caption>
    <View style={{ position: "relative" }}>
      <select aria-label="Тип события" value={value} disabled={disabled}
        onChange={(event) => onChange(event.target.value as DiaryEntry["event_type"])}
        style={{ width: "100%", minHeight: 50, appearance: "none", padding: "12px 44px 12px 16px", borderRadius: 16,
          border: `1px solid ${theme.ruleStrong}`, backgroundColor: theme.card, color: theme.text, fontFamily: theme.fonts.body, fontSize: 16 }}>
        {healthKinds.map((kind) => <option key={kind.value} value={kind.value}>{kind.label}</option>)}
      </select>
      <View pointerEvents="none" style={{ position: "absolute", right: 16, top: 16 }}><ChevronDown size={18} color={theme.secondaryText} /></View>
    </View>
  </View>;
}
