import { Platform, useColorScheme } from "react-native";

import Colors from "@/constants/Colors";

export function useTheme() {
  const scheme = useColorScheme();
  // веб-версия сохраняет фирменную светлую палитру прежнего сайта
  if (Platform.OS === "web") return Colors.light;
  return Colors[scheme === "dark" ? "dark" : "light"];
}

export type Theme = typeof Colors.light;
