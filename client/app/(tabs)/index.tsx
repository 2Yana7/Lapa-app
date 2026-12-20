import { useFocusEffect, useRouter } from "expo-router";
import { Activity, CalendarDays, PawPrint, Plus } from "@/components/icons";
import { observer } from "mobx-react-lite";
import { useCallback, useState } from "react";
import { healthApi } from "@/lib/health-diary";
import { petDiarySummary } from "@/lib/pet-diary-summary";
import { errorMessage } from "@/lib/api-client";
import { ActivityIndicator, StyleSheet, useWindowDimensions, View } from "react-native";

import { PetCard } from "@/components/pets/PetCard";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Accent, Body, Caption, Display, Eyebrow, Title } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";

export default observer(function PetsScreen() {
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const { pets, loaded, error } = petsStore;

  const [reloadKey, setReloadKey] = useState(0);
  const [counts, setCounts] = useState<{ events: number; reminders: number } | null>(null);
  const [countsError, setCountsError] = useState("");
  useFocusEffect(useCallback(() => {
    let active = true;
    void petsStore.load();
    setCounts(null);
    setCountsError("");
    Promise.all([healthApi.history(), healthApi.plans()]).then(([history, plans]) => {
      if (!active) return;
      setCounts(petDiarySummary(history, plans));
    }).catch((failure) => { if (active) setCountsError(errorMessage(failure, "Не удалось загрузить события.")); });
    return () => { active = false; };
  }, [reloadKey]));

  return (
    <Screen safeTop>
      <View style={[styles.hero, wide && styles.heroWide]}>
        <View style={[styles.decor, styles.decorOne]} />
        <View style={[styles.decor, styles.decorTwo]} />
        <View style={styles.headerCopy}>
          <Eyebrow style={styles.heroEyebrow}>Мои питомцы</Eyebrow>
          <Display style={styles.heroTitle}>
            Забота о{wide ? " " : "\n"}<Accent style={[styles.heroAccent, !wide && styles.heroAccentNarrow]}>ваших питомцах</Accent>
          </Display>
        </View>
        <Button title="Добавить питомца" variant="secondary" icon={Plus} onPress={() => router.push("/pet/new")} style={styles.add} />
      </View>

      {error || countsError ? <View style={{ gap: space.sm }}><Notice tone="error">{error || countsError}</Notice><Button title="Повторить загрузку" variant="secondary" onPress={() => setReloadKey(value => value + 1)} /></View> : null}

      <View style={[styles.stats, !wide && styles.statsStack]}>
        <StatCard icon={PawPrint} value={loaded ? pets.length : "—"} label="питомцев" />
        <StatCard icon={Activity} value={counts?.events ?? "—"} label="событий сегодня" />
        <StatCard icon={CalendarDays} value={counts?.reminders ?? "—"} label="активных напоминаний" />
      </View>

      {!loaded ? (
        error ? null : <ActivityIndicator color={theme.tint} />
      ) : pets.length === 0 ? (
        <Card muted style={styles.empty}>
          <PawPrint color={theme.accent} size={36} />
          <Title>Добавьте первого питомца</Title>
          <Body tone="muted" style={styles.center}>
            Расскажите о питомце: его весе, возрасте и особенностях здоровья. Эти сведения пригодятся при выборе корма и расчёте порций.
          </Body>
        </Card>
      ) : (
        <View style={styles.petGrid}>
          {pets.map((pet) => (
            <View key={pet.id} style={styles.petGridItem}>
              <PetCard pet={pet} />
            </View>
          ))}
        </View>
      )}

    </Screen>
  );
});

function StatCard({ icon: Icon, value, label }: { icon: typeof PawPrint; value: number | string; label: string }) {
  const theme = useTheme();

  return (
    <Card style={styles.statCard}>
      <Icon color={theme.accent} size={25} />
      <View style={styles.statCopy}>
        <Title>{value}</Title>
        <Caption>{label}</Caption>
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  hero: { minHeight: 310, borderRadius: 32, padding: space.xxl, gap: space.xl, overflow: "hidden", backgroundColor: "#080B32" },
  heroWide: { minHeight: 340, padding: 46, flexDirection: "row", justifyContent: "space-between", alignItems: "flex-end" },
  headerCopy: { gap: space.md, flex: 1, zIndex: 1 },
  heroEyebrow: { color: "#ECAAC5" },
  heroTitle: { color: "#FFFDFC", maxWidth: 900 },
  heroAccent: { color: "#ECAAC5", fontSize: 54, lineHeight: 59 },
  heroAccentNarrow: { fontSize: 44, lineHeight: 46 },
  decor: { position: "absolute", borderRadius: 999, backgroundColor: "rgba(236,170,197,0.12)" },
  decorOne: { width: 310, height: 310, right: -80, top: -155 },
  decorTwo: { width: 180, height: 180, right: 170, bottom: -125 },
  add: { alignSelf: "flex-start" },
  stats: { flexDirection: "row", gap: space.lg },
  statsStack: { flexDirection: "column" },
  statCard: { flex: 1, minWidth: 180, flexDirection: "row", alignItems: "center", gap: space.lg, paddingVertical: space.lg, boxShadow: "none" },
  statCopy: { gap: 0 },
  petGrid: { flexDirection: "row", flexWrap: "wrap", gap: space.lg },
  petGridItem: { flexGrow: 1, flexBasis: 330, maxWidth: 520 },
  empty: { alignItems: "center", paddingVertical: space.xxxl },
  center: { textAlign: "center" },
});
