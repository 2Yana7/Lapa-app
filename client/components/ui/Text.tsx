import { Text as RNText, StyleSheet, useWindowDimensions, type TextProps as RNTextProps } from "react-native";

import { fontSize, lineHeight } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

// иерархия текста: Manrope отвечает за интерфейс, а курсивная антиква
// используется только как редкий акцент в крупных заголовках
type Tone = "default" | "muted" | "accent" | "danger" | "positive" | "warning";

type Props = RNTextProps & { tone?: Tone };

function useToneColor(tone: Tone) {
  const theme = useTheme();
  if (tone === "muted") return theme.secondaryText;
  if (tone === "accent") return theme.accent;
  if (tone === "danger") return theme.destructive;
  if (tone === "positive") return theme.positive;
  if (tone === "warning") return theme.warning;
  return theme.text;
}

// заголовок экрана — одна вещь на экране
export function Display({ tone = "default", style, ...props }: Props) {
  const theme = useTheme();
  const { width } = useWindowDimensions();
  const color = useToneColor(tone);
  return (
    <RNText
      accessibilityRole="header"
      {...props}
      style={[styles.display, width >= 900 && styles.displayWide, { color, fontFamily: theme.fonts.display }, style]}
    />
  );
}

export function Title({ tone = "default", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText accessibilityRole="header" {...props} style={[styles.title, { color, fontFamily: theme.fonts.display }, style]} />;
}

// заголовок секции, строка-акцент внутри карточки
export function Emphasis({ tone = "default", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText {...props} style={[styles.emphasis, { color, fontFamily: theme.fonts.bodyStrong }, style]} />;
}

export function Body({ tone = "default", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText {...props} style={[styles.body, { color, fontFamily: theme.fonts.body }, style]} />;
}

// служебная строка: пояснение под полем, источник. По умолчанию приглушённая
export function Caption({ tone = "muted", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText {...props} style={[styles.caption, { color, fontFamily: theme.fonts.body }, style]} />;
}

// метка над заголовком прописными. Не больше одной на экране
export function Eyebrow({ tone = "accent", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText {...props} style={[styles.eyebrow, { color, fontFamily: theme.fonts.display }, style]} />;
}

export function Accent({ tone = "default", style, ...props }: Props) {
  const theme = useTheme();
  const color = useToneColor(tone);
  return <RNText {...props} style={[styles.accent, { color, fontFamily: theme.fonts.accent }, style]} />;
}

const styles = StyleSheet.create({
  display: { fontSize: fontSize.display, lineHeight: lineHeight.display, letterSpacing: -0.4 },
  displayWide: { fontSize: 54, lineHeight: 59, letterSpacing: -1.5 },
  title: { fontSize: fontSize.title, lineHeight: lineHeight.title },
  emphasis: { fontSize: fontSize.emphasis, lineHeight: lineHeight.emphasis },
  body: { fontSize: fontSize.body, lineHeight: lineHeight.body },
  caption: { fontSize: fontSize.caption, lineHeight: lineHeight.caption },
  eyebrow: { fontSize: 12, lineHeight: 17, letterSpacing: 1.8, textTransform: "uppercase" },
  accent: { fontSize: 40, lineHeight: 42 },
});
