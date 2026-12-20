import { ChevronDown, ChevronUp } from "@/components/icons";
import { useState, type ReactNode } from "react";
import { Pressable, StyleSheet, View } from "react-native";

import { Caption, Emphasis } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

// замена <details>: заголовок-кнопка и скрытое содержимое
export function Collapsible({ title, subtitle, children, initiallyOpen = false }: { title: string; subtitle?: string; children: ReactNode; initiallyOpen?: boolean }) {
  const theme = useTheme();
  const [open, setOpen] = useState(initiallyOpen);
  const Icon = open ? ChevronUp : ChevronDown;

  return (
    <View style={styles.wrap}>
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)} style={styles.header}>
        <View style={styles.titles}>
          <Emphasis>{title}</Emphasis>
          {subtitle ? <Caption>{subtitle}</Caption> : null}
        </View>
        <Icon color={theme.secondaryText} size={20} />
      </Pressable>
      {open && <View style={styles.body}>{children}</View>}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: space.md },
  header: { flexDirection: "row", alignItems: "center", gap: space.md, minHeight: 44 },
  titles: { flex: 1, gap: 2 },
  body: { gap: space.lg },
});
