import type { ReactNode } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { COLUMN_MAX, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

// экран с прокруткой: колонка контента по центру и не шире COLUMN_MAX в
// широком вебе, отступ сверху под статус-бар, если у экрана нет шапки
export function Screen({ children, safeTop, maxWidth = COLUMN_MAX }: { children: ReactNode; safeTop?: boolean; maxWidth?: number }) {
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const wide = width >= 900;

  return (
    <KeyboardAvoidingView style={[styles.flex, { backgroundColor: theme.background }]} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView
        style={styles.flex}
        contentContainerStyle={[
          styles.content,
          wide && styles.contentWide,
          { paddingTop: (safeTop ? insets.top : 0) + (wide ? space.huge : space.xl), paddingBottom: insets.bottom + space.huge },
        ]}
        keyboardShouldPersistTaps="handled"
      >
        <View style={[styles.column, { maxWidth }]}>{children}</View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  content: { paddingHorizontal: space.xl },
  contentWide: { paddingHorizontal: space.huge },
  column: { width: "100%", alignSelf: "center", gap: space.xl },
});
