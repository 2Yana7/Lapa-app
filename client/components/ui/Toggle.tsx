import { Pressable, StyleSheet, Switch } from "react-native";

import { Body } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

export function Toggle({ label, value, onChange }: { label: string; value: boolean; onChange: (value: boolean) => void }) {
  const theme = useTheme();
  return (
    <Pressable accessibilityRole="switch" accessibilityState={{ checked: value }} onPress={() => onChange(!value)} style={styles.row}>
      <Body style={styles.label}>{label}</Body>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: theme.tint, false: theme.ruleStrong }} thumbColor={theme.card} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: space.md, minHeight: 44 },
  label: { flex: 1 },
});
