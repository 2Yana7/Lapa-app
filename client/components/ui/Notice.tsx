import { StyleSheet, View } from "react-native";

import { Body } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

type Tone = "error" | "info" | "warning";

export function Notice({ tone = "info", children }: { tone?: Tone; children: string | string[] }) {
  const theme = useTheme();
  const palette = {
    error: { bg: theme.destructiveSoft, fg: "danger" as const },
    warning: { bg: theme.warningSoft, fg: "default" as const },
    info: { bg: theme.positiveSoft, fg: "default" as const },
  }[tone];
  const lines = Array.isArray(children) ? children : [children];

  return (
    <View accessibilityRole={tone === "error" ? "alert" : undefined} style={[styles.box, { backgroundColor: palette.bg }]}>
      {lines.map((line) => (
        <Body key={line} tone={palette.fg}>
          {lines.length > 1 ? `• ${line}` : line}
        </Body>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { borderRadius: radius.md, padding: space.lg, gap: space.xs },
});
