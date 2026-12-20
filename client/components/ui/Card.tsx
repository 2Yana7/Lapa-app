import { StyleSheet, View, type ViewProps } from "react-native";

import { radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

export function Card({ style, muted, ...props }: ViewProps & { muted?: boolean }) {
  const theme = useTheme();
  return <View style={[styles.card, { backgroundColor: muted ? theme.cardMuted : theme.card, borderColor: theme.separator }, style]} {...props} />;
}

const styles = StyleSheet.create({
  card: {
    borderWidth: 1,
    borderRadius: radius.lg,
    padding: space.xl,
    gap: space.md,
    boxShadow: "0 14px 38px rgba(8, 11, 50, 0.055)",
  },
});
