import { useFocusEffect, useRouter } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ChevronRight, History } from "@/components/icons";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Body, Caption, Display, Emphasis, Eyebrow, Title } from "@/components/ui/Text";
import { COLUMN_MAX, radius, space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { useTheme, type Theme } from "@/lib/theme";
import type { AnalysisListItem } from "@/lib/types";

// история анализов: и с питомцем, и без. Обновляется при каждом заходе на вкладку
export default function HistoryScreen() {
  const theme = useTheme();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setItems(await api.analyses());
      setError("");
    } catch (loadError) {
      setError(errorMessage(loadError, "Не удалось загрузить историю"));
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  return (
    <ScrollView
      style={{ backgroundColor: theme.background }}
      contentContainerStyle={[styles.content, { paddingTop: insets.top + space.xl, paddingBottom: insets.bottom + space.huge }]}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={async () => {
            setRefreshing(true);
            await load();
            setRefreshing(false);
          }}
        />
      }
    >
      <View style={styles.column}>
        <View style={styles.header}>
          <Eyebrow>Ваши записи</Eyebrow>
          <Display>История анализов</Display>
        </View>

        {error ? <Notice tone="error">{error}</Notice> : null}

        {items === null ? (
          <ActivityIndicator color={theme.tint} />
        ) : items.length === 0 ? (
          <Card muted style={styles.empty}>
            <History color={theme.accent} size={36} />
            <Title>Здесь будут ваши анализы</Title>
            <Body tone="muted" style={styles.center}>
              После проверки корма результат сохранится здесь. К нему можно вернуться в любое время.
            </Body>
          </Card>
        ) : (
          items.map((item) => (
            <HistoryRow
              key={item.id}
              item={item}
              onPress={() => router.push({ pathname: "/analysis/[id]", params: { id: String(item.id) } })}
            />
          ))
        )}
      </View>
    </ScrollView>
  );
}

function HistoryRow({ item, onPress }: { item: AnalysisListItem; onPress: () => void }) {
  const theme = useTheme();
  const date = new Date(item.created_at).toLocaleDateString("ru-RU", { day: "numeric", month: "long" });

  return (
    <Pressable accessibilityRole="link" accessibilityLabel={`Анализ ${item.food.name}`} onPress={onPress} style={({ pressed }) => pressed && { opacity: 0.8 }}>
      <Card style={styles.row}>
        <View style={[styles.marker, { backgroundColor: toneColor(theme, item.tone) }]} />
        <View style={styles.rowText}>
          <Emphasis numberOfLines={1}>{item.food.name}</Emphasis>
          <Body numberOfLines={2}>{item.title}</Body>
          <View style={styles.metaRow}>
            {item.pet ? (
              <View style={[styles.petBadge, { backgroundColor: theme.accentSoft }] }>
                <Caption tone="default">{item.pet.species === "cat" ? "🐈" : "🐕"} {item.pet.name}</Caption>
              </View>
            ) : (
              <Caption>Без питомца</Caption>
            )}
            <Caption>{[item.food.brand, date].filter(Boolean).join(" · ")}</Caption>
          </View>
        </View>
        <ChevronRight color={theme.secondaryText} size={20} />
      </Card>
    </Pressable>
  );
}

function toneColor(theme: Theme, tone: AnalysisListItem["tone"]) {
  if (tone === "positive") return theme.positive;
  if (tone === "warning") return theme.warning;
  if (tone === "critical") return theme.destructive;
  return theme.secondaryText;
}

const styles = StyleSheet.create({
  content: { paddingHorizontal: space.xl },
  column: { width: "100%", maxWidth: COLUMN_MAX, alignSelf: "center", gap: space.lg },
  header: { gap: space.sm },
  empty: { alignItems: "center", paddingVertical: space.xxxl },
  center: { textAlign: "center" },
  row: { flexDirection: "row", alignItems: "center", gap: space.md, padding: space.lg },
  marker: { width: 6, alignSelf: "stretch", borderRadius: radius.pill },
  rowText: { flex: 1, gap: 2 },
  metaRow: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: space.sm, paddingTop: space.xs },
  petBadge: { borderRadius: radius.pill, paddingHorizontal: space.sm, paddingVertical: 3 },
});
