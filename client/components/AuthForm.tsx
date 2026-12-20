import { Link, useRouter } from "expo-router";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Pressable, StyleSheet, useWindowDimensions, View } from "react-native";

import { Logo } from "@/components/Logo";
import { Eye, EyeOff } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Eyebrow } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { authStore } from "@/lib/stores/rootStore";
import { useTheme } from "@/lib/theme";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const theme = useTheme();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const isRegistering = mode === "register";
  const [consent, setConsent] = useState(false);
  const [privacy, setPrivacy] = useState<{version: string; ready: boolean} | null>(null);
  useEffect(() => { if (isRegistering) api.privacy().then(setPrivacy).catch(() => setPrivacy(null)); }, [isRegistering]);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    setError("");
    setSubmitting(true);
    try {
      if (isRegistering) {
        if (!consent || !privacy?.ready) throw new Error("Сначала ознакомьтесь с условиями обработки данных.");
        await authStore.register(username.trim(), email.trim(), password, privacy.version);
        router.push("/verify");
      } else if (!(await authStore.login(username.trim(), password))) {
        // пароль верный, но почта ещё не подтверждена
        router.push("/verify");
      }
      // после входа на главную переведёт Stack.Protected в корневом layout
    } catch (requestError) {
      setError(errorMessage(requestError, "Не удалось войти"));
    } finally {
      setSubmitting(false);
    }
  };

  const form = (
    <View style={styles.formWrap}>
      <Card style={styles.formCard}>
        <Eyebrow>Добро пожаловать</Eyebrow>
        <Display style={{ fontSize: 26, lineHeight: 32 }}>{isRegistering ? "Создайте аккаунт" : "С возвращением"}</Display>

        <TextField label={isRegistering ? "Имя пользователя" : "Имя пользователя или email"} value={username} onChangeText={setUsername} autoCapitalize="none" autoComplete="username" textContentType="username" />
        {isRegistering && (
          <TextField label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" textContentType="emailAddress" />
        )}
        <TextField
          label="Пароль"
          value={password}
          onChangeText={setPassword}
          secureTextEntry={!showPassword}
          trailingIcon={showPassword ? EyeOff : Eye}
          trailingLabel={showPassword ? "Скрыть пароль" : "Показать пароль"}
          onTrailingPress={() => setShowPassword((visible) => !visible)}
          autoComplete={isRegistering ? "new-password" : "current-password"}
          textContentType={isRegistering ? "newPassword" : "password"}
          hint={isRegistering ? "Не короче 8 символов" : undefined}
          onSubmitEditing={submit}
        />

        {isRegistering && <>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            <Pressable accessibilityRole="checkbox" accessibilityLabel="Согласие на обработку персональных данных" accessibilityState={{ checked: consent }} onPress={() => setConsent(value => !value)} style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>
              <View style={{ width: 22, height: 22, borderWidth: 1.5, borderColor: theme.text, borderRadius: 5, alignItems: "center", justifyContent: "center", backgroundColor: consent ? theme.accentSoft : theme.card }}>
                <Body>{consent ? "✓" : ""}</Body>
              </View>
            </Pressable>
            <Caption style={{ flex: 1 }}>Даю согласие на <Link href="/privacy" style={{ textDecorationLine: "underline" }}>обработку персональных данных</Link></Caption>
          </View>
          {privacy && !privacy.ready ? <Notice tone="error">Регистрация временно закрыта: документы готовятся. Существующий аккаунт доступен через вход.</Notice> : null}
        </>}
        {error ? <Notice tone="error">{error}</Notice> : null}

        {!isRegistering ? <Link href="/forgot-password" style={{ color: theme.text, alignSelf: "flex-end" }}>
          Забыли пароль?
        </Link> : null}

        <Button
          title={isRegistering ? "Зарегистрироваться" : "Войти"}
          loading={submitting}
          disabled={!username.trim() || !password || (isRegistering && (!email.trim() || !consent || !privacy?.ready))}
          onPress={submit}
        />
      </Card>

      <View style={styles.switch}>
        <Caption>{isRegistering ? "Уже есть аккаунт?" : "Ещё нет аккаунта?"}</Caption>
        <Link href={isRegistering ? "/login" : "/register"} replace style={{ color: theme.accent, fontFamily: theme.fonts.display }}>
          {isRegistering ? "Войти" : "Создать аккаунт"}
        </Link>
      </View>
    </View>
  );

  if (!wide) {
    return (
      <Screen safeTop maxWidth={460}>
        <View style={styles.mobileHero}>
          <Logo size={56} />
          <Body tone="muted">Питание, вес и записи о здоровье ваших питомцев — в одном месте.</Body>
        </View>
        {form}
      </Screen>
    );
  }

  return (
    <View style={styles.authShell}>
      <View style={styles.heroPanel}>
        <Logo size={56} light />
        <View style={styles.heroCopy}>
          <Eyebrow>Для кошек и собак</Eyebrow>
          <Display style={styles.heroTitle}>Поможем заботиться о вашем питомце</Display>
        </View>
        <View style={styles.features}>
          {['Профиль питомца', 'История ухода', 'Анализ состава'].map((item) => (
            <View key={item} style={styles.featureChip}>
              <Body style={styles.featureText}>{item}</Body>
            </View>
          ))}
        </View>
      </View>
      <View style={styles.formPanel}>{form}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  authShell: { flex: 1, minHeight: "100%", flexDirection: "row", backgroundColor: "#F5F0E8" },
  heroPanel: { flex: 1.15, minHeight: "100%", paddingHorizontal: 72, paddingVertical: 54, justifyContent: "space-between", backgroundColor: "#080B32" },
  heroCopy: { gap: space.lg, maxWidth: 700 },
  heroTitle: { color: "#FFFFFF", fontSize: 64, lineHeight: 69 },
  features: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  featureChip: { paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: 999, backgroundColor: "rgba(255,255,255,0.07)", borderWidth: 1, borderColor: "rgba(255,255,255,0.09)" },
  featureText: { color: "#F8F2EB", fontSize: 13 },
  formPanel: { flex: 0.85, minHeight: "100%", alignItems: "center", justifyContent: "center", padding: 32 },
  formWrap: { width: "100%", maxWidth: 420, gap: space.lg },
  formCard: { padding: space.xxxl },
  mobileHero: { gap: space.md, paddingTop: space.xxl },
  switch: { flexDirection: "row", gap: space.sm, justifyContent: "center", alignItems: "center" },
});
