import { View } from "react-native";
import { Caption } from "./Text";
import { ChevronDown } from "@/components/icons";
import { useTheme } from "@/lib/theme";
import type { SelectFieldProps } from "./SelectField";

export function SelectField({ label, value, options, onChange, disabled }: SelectFieldProps) {
  const theme = useTheme();
  return <View style={{ gap: 8 }}>
    <Caption>{label}</Caption>
    <View style={{ position: "relative" }}>
      <select aria-label={label} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}
        style={{ width: "100%", minHeight: 50, appearance: "none", padding: "12px 42px 12px 16px", borderRadius: 16,
          border: `1px solid ${theme.ruleStrong}`, backgroundColor: theme.card, color: theme.text, fontFamily: theme.fonts.body, fontSize: 16 }}>
        {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </select>
      <View pointerEvents="none" style={{ position: "absolute", right: 16, top: 16 }}><ChevronDown size={18} color={theme.secondaryText} /></View>
    </View>
  </View>;
}
