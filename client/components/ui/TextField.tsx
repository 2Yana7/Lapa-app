import { forwardRef, useState } from "react";
import { Pressable, StyleSheet, TextInput, View, type TextInputProps } from "react-native";

import type { LucideIcon } from "@/components/icons";
import { Caption } from "@/components/ui/Text";
import { fontSize, radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";

type Props = TextInputProps & {
  // подпись над полем: плейсхолдер исчезает с первой буквой и подписью не считается
  label?: string;
  hint?: string;
  trailingIcon?: LucideIcon;
  trailingLabel?: string;
  onTrailingPress?: () => void;
};

export const TextField = forwardRef<TextInput, Props>(function TextField(
  {
    label,
    hint,
    style,
    onFocus,
    onBlur,
    multiline,
    trailingIcon: TrailingIcon,
    trailingLabel,
    onTrailingPress,
    ...props
  },
  ref,
) {
  const theme = useTheme();
  const [focused, setFocused] = useState(false);

  return (
    <View style={styles.wrap}>
      {label && <Caption style={styles.label}>{label}</Caption>}
      <View style={styles.field}>
        <TextInput
          ref={ref}
          placeholderTextColor={theme.placeholder}
          multiline={multiline}
          // android центрирует многострочный текст по вертикали без этого
          textAlignVertical={multiline ? "top" : undefined}
          accessibilityLabel={props.accessibilityLabel ?? label ?? props.placeholder}
          onFocus={(e) => {
            setFocused(true);
            onFocus?.(e);
          }}
          onBlur={(e) => {
            setFocused(false);
            onBlur?.(e);
          }}
          style={[
            styles.input,
            multiline && styles.multiline,
            TrailingIcon && styles.inputWithAction,
            { color: theme.text, fontFamily: theme.fonts.body, backgroundColor: theme.card, borderColor: focused ? theme.tint : theme.ruleStrong },
            style,
          ]}
          {...props}
        />
        {TrailingIcon && onTrailingPress ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={trailingLabel}
            hitSlop={8}
            onPress={onTrailingPress}
            style={({ pressed }) => [styles.trailing, pressed && styles.trailingPressed]}
          >
            <TrailingIcon color={theme.secondaryText} size={20} />
          </Pressable>
        ) : null}
      </View>
      {hint && <Caption>{hint}</Caption>}
    </View>
  );
});

const styles = StyleSheet.create({
  wrap: { gap: space.xs + 2 },
  field: { position: "relative" },
  label: { marginLeft: space.xs },
  input: { minHeight: 50, borderWidth: 1, borderRadius: radius.md, paddingHorizontal: space.lg, paddingVertical: space.md, fontSize: fontSize.body },
  inputWithAction: { paddingRight: 56 },
  trailing: { position: "absolute", right: space.md, top: 0, bottom: 0, justifyContent: "center", alignItems: "center", paddingHorizontal: space.xs },
  trailingPressed: { opacity: 0.55 },
  multiline: { minHeight: 180 },
});
