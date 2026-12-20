import { Link } from "expo-router";
import { ChevronRight } from "@/components/icons";
import { Pressable, StyleSheet, View } from "react-native";

import { PetAvatar } from "@/components/pets/PetAvatar";
import { Card } from "@/components/ui/Card";
import { Body, Caption, Eyebrow, Title } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { activityNames, formatAge } from "@/lib/format";
import { petKindLabel, neuteredStatusLabel } from "@/lib/pet-labels";
import { useTheme } from "@/lib/theme";
import type { Pet } from "@/lib/types";

export function PetCard({ pet }: { pet: Pet }) {
  const theme = useTheme();
  const tags = [...pet.allergies.map((item) => `Аллергия: ${item.name}`), ...pet.conditions.map((item) => item.name)];
  const darkHero = pet.species === "cat";
  const heroColor = darkHero ? "#080B32" : "#ECAAC5";

  return (
    <Link href={{ pathname: "/pet/[id]", params: { id: String(pet.id) } }} asChild>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel={`Открыть профиль ${pet.name}`}
        style={({ pressed }) => [styles.pressable, pressed && styles.pressed]}
      >
        <Card style={styles.card}>
          <View style={[styles.hero, { backgroundColor: heroColor }]}>
            <View style={styles.heroTop}>
              <View style={[styles.kindBadge, darkHero && styles.kindBadgeDark]}>
                <Eyebrow style={[styles.kindLabel, { color: darkHero ? "#ECAAC5" : theme.text }]}>
                  {petKindLabel(pet)}
                </Eyebrow>
              </View>
              <View style={styles.openButton}>
                <ChevronRight color="#080B32" size={20} />
              </View>
            </View>
            <View style={[styles.decorativeCircle, styles.circleOne]} />
            <View style={[styles.decorativeCircle, styles.circleTwo]} />
            <View style={styles.avatarRing}>
              <PetAvatar uri={pet.avatar_url} species={pet.species} size={112} />
            </View>
          </View>

          <View style={styles.content}>
            <View style={styles.titleBlock}>
              <Title numberOfLines={1}>{pet.name}</Title>
              <Caption numberOfLines={1}>
                {pet.breed || "Порода не указана"} · {formatAge(pet.birth_date)}
              </Caption>
            </View>

            <View style={styles.stats}>
              <Stat label="Вес" value={`${pet.current_weight_kg} кг`} />
              <Stat label="Активность" value={activityNames[pet.activity_level]} />
              <Stat label="Статус" value={neuteredStatusLabel(pet)} />
            </View>

            {tags.length > 0 ? (
              <View style={styles.tags}>
                {tags.slice(0, 2).map((tag) => (
                  <View key={tag} style={[styles.tag, { backgroundColor: theme.cardMuted }]}>
                    <Caption tone="default">{tag}</Caption>
                  </View>
                ))}
                {tags.length > 2 ? <Caption>+ ещё {tags.length - 2}</Caption> : null}
              </View>
            ) : (
              <Body tone="muted">Особенности здоровья не указаны</Body>
            )}
          </View>
        </Card>
      </Pressable>
    </Link>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.stat}>
      <Caption>{label}</Caption>
      <Body numberOfLines={1}>{value}</Body>
    </View>
  );
}

const styles = StyleSheet.create({
  pressable: { flex: 1 },
  pressed: { opacity: 0.84, transform: [{ scale: 0.995 }] },
  card: { padding: 0, gap: 0, overflow: "hidden", minHeight: 390 },
  hero: { height: 200, padding: space.lg, alignItems: "center", justifyContent: "flex-end", overflow: "hidden" },
  heroTop: { position: "absolute", top: space.lg, left: space.lg, right: space.lg, flexDirection: "row", justifyContent: "space-between", zIndex: 2 },
  kindBadge: {
    minWidth: 92,
    height: 36,
    backgroundColor: "rgba(255,253,252,0.72)",
    borderRadius: radius.pill,
    paddingHorizontal: space.md,
    alignItems: "center",
    justifyContent: "center",
  },
  kindBadgeDark: { backgroundColor: "rgba(255,255,255,0.08)" },
  kindLabel: { lineHeight: 16, textAlign: "center", includeFontPadding: false },
  openButton: { width: 36, height: 36, borderRadius: 18, backgroundColor: "rgba(255,255,255,0.88)", alignItems: "center", justifyContent: "center" },
  avatarRing: { padding: 5, borderRadius: radius.pill, backgroundColor: "#FFFDFC", zIndex: 1, transform: [{ translateY: 12 }] },
  decorativeCircle: { position: "absolute", borderRadius: radius.pill, backgroundColor: "rgba(255,255,255,0.14)" },
  circleOne: { width: 180, height: 180, left: -55, bottom: -85 },
  circleTwo: { width: 120, height: 120, right: -30, top: 28 },
  content: { padding: space.xl, gap: space.lg },
  titleBlock: { gap: 2, alignItems: "center" },
  stats: { flexDirection: "row", gap: space.sm },
  stat: { flex: 1, minWidth: 0, borderRadius: radius.md, backgroundColor: "#F5F0E8", padding: space.md, gap: 2 },
  tags: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: space.sm },
  tag: { borderRadius: radius.pill, paddingHorizontal: space.md, paddingVertical: space.xs },
});
