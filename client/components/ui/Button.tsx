import type { LucideIcon } from "@/components/icons";
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type PressableProps, type StyleProp, type ViewStyle } from "react-native";

import { fontSize, radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

// primary — одно главное действие экрана; secondary — рядом с ним, на
// поверхности карточки; destructive — контур цвета ошибки, чтобы «удалить»
// никогда не выглядело главным действием
type Variant = "primary" | "secondary" | "destructive" | "plain";

type Props = Omit<PressableProps, "style"> & {
  title: string;
  variant?: Variant;
  loading?: boolean;
  icon?: LucideIcon;
  style?: StyleProp<ViewStyle>;
};

export function Button({ title, variant = "primary", loading, disabled, icon: Icon, style, ...props }: Props) {
  const theme = useTheme();
  const colors = {
    primary: { bg: theme.tint, border: theme.tint, label: theme.onTint },
    secondary: { bg: theme.accentSoft, border: "transparent", label: theme.text },
    destructive: { bg: "transparent", border: theme.destructive, label: theme.destructive },
    plain: { bg: "transparent", border: "transparent", label: theme.text },
  }[variant];
  const inactive = disabled || loading;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: !!inactive, busy: !!loading }}
      disabled={inactive}
      style={({ pressed }) => [
        styles.base,
        variant === "plain" && styles.plain,
        { backgroundColor: colors.bg, borderColor: colors.border },
        pressed && { opacity: 0.75 },
        inactive && { opacity: 0.5 },
        style,
      ]}
      {...props}
    >
      {loading ? (
        <ActivityIndicator color={colors.label} />
      ) : (
        <View style={styles.row}>
          {Icon && <Icon size={18} color={colors.label} />}
          <Text style={[styles.label, { color: colors.label, fontFamily: theme.fonts.display }]}>{title}</Text>
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: 46,
    paddingVertical: space.sm,
    paddingHorizontal: space.xl,
    borderWidth: 1,
    borderRadius: radius.pill,
    alignItems: "center",
    justifyContent: "center",
  },
  plain: { minHeight: 44, paddingHorizontal: space.md },
  row: { flexDirection: "row", alignItems: "center", gap: space.sm },
  label: { fontSize: fontSize.body, textAlign: "center" },
});
