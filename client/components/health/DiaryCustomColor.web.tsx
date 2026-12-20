import { View } from "react-native";

import { Caption } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";
import type { ColorProps } from "./DiaryCustomColor";

export function DiaryCustomColor({ value, onChange, disabled }: ColorProps) {
  const theme = useTheme();
  return (
    <View style={{ flexDirection: "row", gap: space.sm, alignItems: "center" }}>
      <input type="color" aria-label="Свой цвет события" value={value || "#8064B2"} disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        style={{ width: 40, height: 36, padding: 2, cursor: "pointer", borderRadius: 8,
          backgroundColor: theme.card, border: `1px solid ${theme.ruleStrong}` }} />
      <Caption>Свой цвет</Caption>
    </View>
  );
}
