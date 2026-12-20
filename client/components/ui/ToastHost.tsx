import { observer } from "mobx-react-lite";
import { useEffect } from "react";
import { StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Body } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { useTheme } from "@/lib/theme";
import { toastStore } from "@/lib/toast";

export const ToastHost = observer(function ToastHost() {
  const theme = useTheme();
  const insets = useSafeAreaInsets();
  const { message, id } = toastStore;

  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => toastStore.clear(id), 3200);
    return () => clearTimeout(timer);
  }, [message, id]);

  if (!message) return null;

  return (
    <View pointerEvents="none" style={[styles.wrap, { bottom: insets.bottom + space.huge + space.xxl }]}>
      <View accessibilityLiveRegion="polite" style={[styles.toast, { backgroundColor: theme.text }]}>
        <Body style={{ color: theme.background }}>{message}</Body>
      </View>
    </View>
  );
});

const styles = StyleSheet.create({
  wrap: { position: "absolute", left: space.xl, right: space.xl, alignItems: "center" },
  toast: { maxWidth: 520, borderRadius: radius.pill, paddingHorizontal: space.xl, paddingVertical: space.md },
});
