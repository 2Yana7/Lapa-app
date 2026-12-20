import { Pressable, StyleSheet, Text, View } from "react-native";

import { Caption } from "@/components/ui/Text";
import { fontSize, radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

// замена <select>: варианты чипами с переносом строк. В RN нет нативного
// выпадающего списка, а чипы одинаково работают пальцем и мышью и сразу
// показывают все варианты — их в формах корма не больше 13
type Option<T extends string> = { value: T; label: string };

type Props<T extends string> = {
  label?: string;
  value: T;
  options: readonly Option<T>[];
  onChange: (value: T) => void;
};

export function Choice<T extends string>({ label, value, options, onChange }: Props<T>) {
  const theme = useTheme();

  return (
    <View style={styles.wrap} accessibilityRole="radiogroup" accessibilityLabel={label}>
      {label && <Caption style={styles.label}>{label}</Caption>}
      <View style={styles.chips}>
        {options.map((option) => {
          const selected = option.value === value;
          return (
            <Pressable
              key={option.value}
              accessibilityRole="radio"
              accessibilityLabel={option.label}
              accessibilityState={{ checked: selected }}
              aria-checked={selected}
              onPress={() => onChange(option.value)}
              style={({ pressed }) => [
                styles.chip,
                { backgroundColor: selected ? theme.tint : theme.card, borderColor: selected ? theme.tint : theme.ruleStrong },
                pressed && { opacity: 0.75 },
              ]}
            >
              <Text style={[styles.chipText, { color: selected ? theme.onTint : theme.text, fontFamily: theme.fonts.body }]}>{option.label}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.xs + 2 },
  label: { marginLeft: space.xs },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  chip: { minHeight: 40, justifyContent: "center", paddingHorizontal: space.lg, borderWidth: 1, borderRadius: radius.pill },
  chipText: { fontSize: fontSize.body },
});
