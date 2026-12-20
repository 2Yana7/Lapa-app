import { Tabs } from "expo-router";
import { BookOpen, FlaskConical, HeartPulse, History, PawPrint, Scale, UserRound, Utensils } from "@/components/icons";
import { useCallback, useEffect, useRef, useState, type ComponentProps } from "react";
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Logo } from "@/components/Logo";
import { WIDE_BREAKPOINT } from "@/constants/tokens";
import { DiaryBadgeContext } from "@/lib/diary-badge";
import { countDueReminders, healthApi, type Reminder } from "@/lib/health-diary";
import { useTheme } from "@/lib/theme";

type TabBarProps = Parameters<NonNullable<ComponentProps<typeof Tabs>["tabBar"]>>[0];

export default function TabsLayout() {
  const theme = useTheme();
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const request = useRef(0);
  const [dueCount, setDueCount] = useState(0);
  const updateBadge = useCallback((plans: Reminder[]) => {
    request.current += 1;
    setDueCount(countDueReminders(plans));
  }, []);

  useEffect(() => {
    async function refreshBadge() {
      const id = ++request.current;
      try {
        const plans = await healthApi.plans();
        if (request.current === id) updateBadge(plans);
      } catch {
        // оставляем последнее число до следующей успешной загрузки
      }
    }

    void refreshBadge();
    const timer = setInterval(() => void refreshBadge(), 60000);
    return () => {
      clearInterval(timer);
      request.current += 1;
    };
  }, [updateBadge]);

  const badge = dueCount > 99 ? "99+" : dueCount || undefined;
  // на широком экране вкладки — боковой панелью, как на прежнем сайте
  const wide = width >= WIDE_BREAKPOINT;

  return (
    <DiaryBadgeContext.Provider value={updateBadge}>
    <Tabs
      tabBar={wide ? (props) => <DesktopTabBar {...props} /> : undefined}
      screenOptions={{
        headerShown: false,
        tabBarPosition: wide ? "left" : "bottom",
        tabBarLabelPosition: "below-icon",
        tabBarActiveTintColor: theme.tint,
        tabBarInactiveTintColor: theme.secondaryText,
        // высота с запасом: иконка 28 + подпись 16 не помещались в стандартные
        // 49 px, и подпись обрезалась. Нижний отступ — под полоску «домой»
        tabBarStyle: { backgroundColor: theme.card, borderTopColor: theme.separator, height: 64 + insets.bottom, paddingTop: 4, paddingBottom: insets.bottom + 4 },
        tabBarLabelStyle: { fontFamily: theme.fonts.display, fontSize: wide ? 15 : 12, lineHeight: wide ? 20 : 16 },
        sceneStyle: { backgroundColor: theme.background },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Питомцы", tabBarIcon: ({ color, size }) => <PawPrint color={color} size={size} /> }} />
      <Tabs.Screen name="weight" options={{ title: "Вес", tabBarIcon: ({ color, size }) => <Scale color={color} size={size} /> }} />
      <Tabs.Screen name="health" options={{
        title: "Журнал здоровья",
        tabBarLabel: "Здоровье",
        tabBarBadge: badge,
        tabBarBadgeStyle: { backgroundColor: "#A23F50", color: "#FFF" },
        tabBarAccessibilityLabel: dueCount ? `Журнал здоровья, невыполненных дел: ${dueCount}` : "Журнал здоровья",
        tabBarIcon: ({ color, size }) => <HeartPulse color={color} size={size} />,
      }} />
      <Tabs.Screen name="feeding" options={{ title: "Питание", tabBarIcon: ({ color, size }) => <Utensils color={color} size={size} /> }} />
      <Tabs.Screen name="food" options={{ title: "Анализ корма", tabBarIcon: ({ color, size }) => <FlaskConical color={color} size={size} /> }} />
      <Tabs.Screen name="history" options={{ title: "История", tabBarIcon: ({ color, size }) => <History color={color} size={size} /> }} />
      <Tabs.Screen name="guide" options={{ title: "Справочник", tabBarIcon: ({ color, size }) => <BookOpen color={color} size={size} /> }} />
      <Tabs.Screen name="account" options={{ title: "Аккаунт", tabBarIcon: ({ color, size }) => <UserRound color={color} size={size} /> }} />
    </Tabs>
    </DiaryBadgeContext.Provider>
  );
}

function DesktopTabBar({ state, descriptors, navigation }: TabBarProps) {
  const theme = useTheme();

  return (
    <View style={styles.sidebar}>
      <Logo light size={46} />

      <View style={styles.navigation}>
        {state.routes.filter((route) => route.name !== "account").map((route) => {
          const index = state.routes.findIndex((item) => item.key === route.key);
          const focused = state.index === index;
          const options = descriptors[route.key].options;
          const color = focused ? "#080B32" : "rgba(255,255,255,0.72)";
          const label = typeof options.title === "string" ? options.title : route.name;

          return (
            <Pressable
              key={route.key}
              accessibilityRole="button"
              accessibilityLabel={options.tabBarAccessibilityLabel ?? label}
              accessibilityState={focused ? { selected: true } : {}}
              onPress={() => {
                const event = navigation.emit({ type: "tabPress", target: route.key, canPreventDefault: true });
                if (!focused && !event.defaultPrevented) navigation.navigate(route.name, route.params);
              }}
              style={({ pressed }) => [styles.navItem, focused && styles.navItemActive, pressed && styles.navItemPressed]}
            >
              {options.tabBarIcon?.({ focused, color, size: 19 })}
              <Text style={[styles.navLabel, { color, fontFamily: theme.fonts.display }]}>{label}</Text>
              {options.tabBarBadge ? (
                <View style={styles.badge}>
                  <Text style={[styles.badgeText, { fontFamily: theme.fonts.display }]}>{options.tabBarBadge}</Text>
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>

      <AccountItem state={state} descriptors={descriptors} navigation={navigation} />
    </View>
  );
}

function UpcomingItem({ icon: Icon, label }: { icon: typeof PawPrint; label: string }) {
  const theme = useTheme();

  return (
    <View style={styles.upcomingItem} accessibilityLabel={`${label}, раздел в разработке`}>
      <Icon color="rgba(255,255,255,0.48)" size={17} />
      <Text style={[styles.upcomingLabel, { fontFamily: theme.fonts.body }]}>{label}</Text>
      <Text style={[styles.soonBadge, { fontFamily: theme.fonts.bodyMedium }]}>скоро</Text>
    </View>
  );
}

function AccountItem({ state, descriptors, navigation }: Pick<TabBarProps, "state" | "descriptors" | "navigation">) {
  const theme = useTheme();
  const route = state.routes.find((item) => item.name === "account");
  if (!route) return null;
  const focused = state.routes[state.index]?.key === route.key;
  const color = focused ? "#080B32" : "rgba(255,255,255,0.72)";
  const label = typeof descriptors[route.key].options.title === "string" ? descriptors[route.key].options.title : "Аккаунт";

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={focused ? { selected: true } : {}}
      onPress={() => navigation.navigate(route.name, route.params)}
      style={({ pressed }) => [styles.account, focused && styles.navItemActive, pressed && styles.navItemPressed]}
    >
      <UserRound color={color} size={19} />
      <Text style={[styles.navLabel, { color, fontFamily: theme.fonts.display }]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  sidebar: {
    width: 250,
    alignSelf: "stretch",
    backgroundColor: "#080B32",
    paddingHorizontal: 22,
    paddingVertical: 32,
  },
  navigation: { gap: 9, marginTop: 64 },
  navItem: { minHeight: 48, borderRadius: 16, paddingHorizontal: 15, flexDirection: "row", alignItems: "center", gap: 13 },
  navItemActive: { backgroundColor: "#ECAAC5" },
  navItemPressed: { opacity: 0.78 },
  navLabel: { flexShrink: 1, fontSize: 14 },
  badge: { marginLeft: "auto", minWidth: 22, minHeight: 22, paddingHorizontal: 5, borderRadius: 999, alignItems: "center", justifyContent: "center", backgroundColor: "#A23F50" },
  badgeText: { color: "#FFF", fontSize: 11 },
  upcoming: { gap: 4, marginTop: 28, paddingTop: 20, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: "rgba(255,255,255,0.14)" },
  upcomingTitle: { color: "rgba(255,255,255,0.42)", fontSize: 10, letterSpacing: 1.5, textTransform: "uppercase", marginBottom: 6 },
  upcomingItem: { minHeight: 33, paddingHorizontal: 7, flexDirection: "row", alignItems: "center", gap: 9 },
  upcomingLabel: { flex: 1, color: "rgba(255,255,255,0.58)", fontSize: 11 },
  soonBadge: { color: "rgba(255,255,255,0.46)", fontSize: 9, borderWidth: 1, borderColor: "rgba(255,255,255,0.18)", borderRadius: 999, paddingHorizontal: 6, paddingVertical: 2 },
  account: { marginTop: "auto", minHeight: 48, borderRadius: 16, paddingHorizontal: 15, flexDirection: "row", alignItems: "center", gap: 13 },
});
