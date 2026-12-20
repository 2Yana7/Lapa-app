import { StyleSheet, Text, View } from "react-native";
import Svg, { Circle, Path, Rect } from "react-native-svg";

import { space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

export function Logo({ size = 40, light, compact }: { size?: number; light?: boolean; compact?: boolean }) {
  const theme = useTheme();
  const wordColor = light ? "#FFFFFF" : theme.text;

  return (
    <View style={styles.row} accessibilityRole="image" accessibilityLabel="Лапа">
      <Svg width={size} height={size} viewBox="0 0 64 64">
        <Rect width="64" height="64" rx="20" fill="#ECAAC5" />
        <Circle cx="20" cy="23" r="6" fill="#080B32" />
        <Circle cx="31" cy="17" r="6" fill="#080B32" />
        <Circle cx="44" cy="22" r="6" fill="#080B32" />
        <Circle cx="49" cy="34" r="5.5" fill="#080B32" />
        <Path fill="#080B32" d="M32 28c-8.2 0-15.5 8.2-15.5 15.2 0 5.2 4 8 8.5 6.1 4.3-1.8 9.7-1.8 14 0 4.5 1.9 8.5-.9 8.5-6.1C47.5 36.2 40.2 28 32 28Z" />
      </Svg>
      {!compact && (
        <View style={styles.wordmark}>
          <Text style={[styles.word, { color: wordColor, fontFamily: theme.fonts.display, fontSize: size * 0.55 }]}>Лапа</Text>
          <Text style={[styles.care, { color: light ? "#ECAAC5" : theme.accent, fontFamily: theme.fonts.accent, fontSize: size * 0.4 }]}>care</Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: space.sm },
  wordmark: { flexDirection: "row", alignItems: "baseline", gap: 5 },
  word: { letterSpacing: -0.7 },
  care: { letterSpacing: 0.2 },
});
