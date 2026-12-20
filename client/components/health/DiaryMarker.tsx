import { StyleSheet, View } from "react-native";

import { useTheme } from "@/lib/theme";

export type DiaryMark = { status: "done" | "planned" | "automatic"; color?: string; repeated?: boolean; overdue?: boolean };

export function DiaryMarker({ status, color, repeated }: DiaryMark) {
  const theme = useTheme();
  const fill = status === "done" ? theme.positive : theme.text;
  return (
    <View style={styles.ring}>
      <View style={[styles.outline, { borderColor: color || "transparent" }]} />
      <View style={[styles.core, status === "automatic"
        ? { borderColor: fill, borderWidth: 1 }
        : { backgroundColor: fill }]} />
      {repeated ? <View style={[styles.repeat, { borderColor: theme.card }]} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  ring: { position: "relative", width: 18, height: 18, flexShrink: 0 },
  outline: { position: "absolute", left: 0, top: 0, width: 18, height: 18, borderRadius: 9, borderWidth: 3 },
  core: { position: "absolute", left: 5, top: 5, width: 8, height: 8, borderRadius: 4 },
  repeat: { position: "absolute", right: -3, top: -3, width: 6, height: 6, borderRadius: 3,
    backgroundColor: "#92929A", borderWidth: 1 },
});
