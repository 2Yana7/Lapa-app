import { CormorantGaramond_600SemiBold_Italic } from "@expo-google-fonts/cormorant-garamond/600SemiBold_Italic";
import { Manrope_400Regular } from "@expo-google-fonts/manrope/400Regular";
import { Manrope_500Medium } from "@expo-google-fonts/manrope/500Medium";
import { Manrope_600SemiBold } from "@expo-google-fonts/manrope/600SemiBold";
import { Manrope_700Bold } from "@expo-google-fonts/manrope/700Bold";
import { useFonts } from "expo-font";
import { Stack, useRouter } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { observer } from "mobx-react-lite";
import { useEffect } from "react";
import { Platform, useColorScheme } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { ToastHost } from "@/components/ui/ToastHost";
import { Button } from "@/components/ui/Button";
import { authStore, petsStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";

export { ErrorBoundary } from "expo-router";

SplashScreen.preventAutoHideAsync();
void authStore.hydrate();

export default function RootLayout() {
  const [loaded, error] = useFonts({
    Manrope_400Regular,
    Manrope_500Medium,
    Manrope_600SemiBold,
    Manrope_700Bold,
    CormorantGaramond_600SemiBold_Italic,
  });

  useEffect(() => {
    if (error) throw error;
  }, [error]);

  useEffect(() => {
    // service worker только в продовой сборке: в разработке его кэш мешал бы
    // видеть свежие правки
    if (Platform.OS === "web" && !__DEV__ && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
  }, []);

  if (!loaded) return null;

  return (
    <SafeAreaProvider>
      <RootNavigator />
      <ToastHost />
    </SafeAreaProvider>
  );
}

const RootNavigator = observer(function RootNavigator() {
  const theme = useTheme();
  const router = useRouter();
  const scheme = useColorScheme();
  const { loading, isAuthenticated } = authStore;

  useEffect(() => {
    if (!loading) SplashScreen.hideAsync();
  }, [loading]);

  // после выхода данные прошлого аккаунта не должны мелькнуть следующему
  useEffect(() => {
    if (!isAuthenticated) {
      petsStore.reset();
    }
  }, [isAuthenticated]);

  if (loading) return null;

  return (
    <>
      <StatusBar style={scheme === "dark" ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: theme.background },
          headerTintColor: theme.text,
          headerTitleStyle: { fontFamily: theme.fonts.display },
          headerShadowVisible: false,
          headerBackTitle: "Назад",
          contentStyle: { backgroundColor: theme.background },
        }}
      >
        {/* защищённые экраны не монтируются без сессии, поэтому не шлют
            запросы без токена; роутер сам переводит на доступный экран */}
        <Stack.Protected guard={!isAuthenticated}>
          <Stack.Screen name="(auth)" options={{ headerShown: false }} />
        </Stack.Protected>
        <Stack.Protected guard={isAuthenticated}>
          <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
          <Stack.Screen name="pet/new" options={{ title: "Новый питомец" }} />
          <Stack.Screen name="pet/[id]/index" options={{ title: "Питомец" }} />
          <Stack.Screen name="pet/[id]/edit" options={{ title: "Изменить профиль питомца" }} />
          <Stack.Screen name="analysis/[id]" options={{
            title: "Анализ корма",
            // при открытии прямой ссылки или перезапуске PWA стек пустой
            // история остаётся доступна даже без браузерной кнопки «назад»
            headerLeft: () => <Button title="История" variant="plain" onPress={() => router.replace("/history")} />,
          }} />
        </Stack.Protected>
        <Stack.Screen name="privacy" options={{
          title: "Персональные данные",
          presentation: "modal",
          headerLeft: () => <Button title="Закрыть" variant="plain" onPress={() => {
            if (router.canGoBack()) router.back();
            else router.replace(isAuthenticated ? "/account" : "/register");
          }} />,
        }} />
      </Stack>
    </>
  );
});
