import { Pressable, StyleSheet, View } from "react-native";

import { Check } from "@/components/icons";
import { Caption } from "@/components/ui/Text";
import { DiaryCustomColor } from "./DiaryCustomColor";
import { space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

const colors = [
  { value: "", label: "Без цвета" },
  { value: "#B05C83", label: "Розовый" },
  { value: "#8064B2", label: "Фиолетовый" },
  { value: "#4483AE", label: "Синий" },
  { value: "#3B8A75", label: "Зелёный" },
  { value: "#C68B31", label: "Золотой" },
  { value: "#CA6656", label: "Коралловый" },
];

export function DiaryColorField({ value, onChange, disabled }: {
  value: string; onChange: (value: string) => void; disabled: boolean;
}) {
  const theme = useTheme();
  return (
    <View style={{ gap: space.sm }}>
      <Caption>Цвет события</Caption>
      <View style={styles.colors}>
        {colors.map((color) => (
          <Pressable key={color.value} accessibilityRole="button" accessibilityLabel={color.label}
            accessibilityState={{ selected: value.toLowerCase() === color.value.toLowerCase() }}
            disabled={disabled} onPress={() => onChange(color.value)}
            style={[styles.swatch, { backgroundColor: color.value || theme.cardMuted,
              borderColor: value.toLowerCase() === color.value.toLowerCase() ? theme.text : "transparent" }]}>
            {value.toLowerCase() === color.value.toLowerCase() ? <Check size={18} color={color.value ? "#FFFFFF" : theme.text} /> : null}
          </Pressable>
        ))}
      </View>
      <DiaryCustomColor value={value} onChange={onChange} disabled={disabled} />
    </View>
  );
}

const styles = StyleSheet.create({
  colors: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  swatch: { width: 36, height: 36, borderRadius: 18, borderWidth: 2, alignItems: "center", justifyContent: "center" },
});
