import { useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, View } from "react-native";
import { Star } from "@/components/icons";
import { Notice } from "@/components/ui/Notice";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/api-client";
import { useTheme } from "@/lib/theme";

export function FavoriteFoodButton({ foodId }: { foodId: number }) {
  const theme = useTheme();
  const [favorite, setFavorite] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useFocusEffect(useCallback(() => {
    let current = true;
    setLoading(true);
    setError("");
    api.food(foodId).then((food) => { if (current) setFavorite(food.is_favorite); })
      .catch((failure) => { if (current) setError(errorMessage(failure, "Не удалось проверить избранное.")); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [foodId]));

  async function toggle() {
    if (saving || loading) return;
    setSaving(true);
    setError("");
    try {
      const result = await api.favoriteFood(foodId, !favorite);
      setFavorite(result.is_favorite);
    } catch (failure) {
      setError(errorMessage(failure, "Не удалось изменить избранное."));
    } finally {
      setSaving(false);
    }
  }

  return <View style={{ gap: 8, alignItems: "flex-start" }}>
    <Pressable accessibilityRole="button"
      accessibilityLabel={favorite ? "Убрать корм из избранного" : "Добавить корм в избранное"}
      accessibilityHint="Избранные корма доступны в разделе Питание"
      accessibilityState={{ selected: favorite, disabled: loading || saving, busy: loading || saving }}
      disabled={loading || saving} onPress={() => void toggle()}
      style={({ pressed }) => ({ width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center",
        backgroundColor: favorite ? theme.accentSoft : theme.card, borderWidth: 1,
        borderColor: favorite ? theme.accent : theme.ruleStrong, opacity: pressed ? 0.65 : 1 })}>
      {loading || saving ? <ActivityIndicator size="small" color={theme.tint} />
        : <Star size={23} color={theme.text} fill={favorite ? theme.accent : "none"} />}
    </Pressable>
    {error ? <Notice tone="error">{error}</Notice> : null}
  </View>;
}
