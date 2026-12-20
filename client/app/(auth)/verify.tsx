import { Redirect, useRouter } from "expo-router";
import { observer } from "mobx-react-lite";
import { useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";

import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Display, Eyebrow } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { space } from "@/constants/tokens";
import { errorMessage } from "@/lib/api-client";
import { authStore } from "@/lib/stores/rootStore";

const RESEND_SECONDS = 60;

// код из письма после регистрации (или входа с неподтверждённой почтой)
// после проверки сразу начинается сессия — Stack.Protected переведёт на главную
export default observer(function VerifyScreen() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(RESEND_SECONDS);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  const pending = authStore.pending;

  useEffect(() => {
    if (pending?.demo_code) setCode(pending.demo_code);
  }, [pending?.demo_code]);

  if (!pending) return <Redirect href="/login" />;

  const verify = async () => {
    if (code.length !== 6 || submitting || resending) return;
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      await authStore.verifyEmail(code);
    } catch (verifyError) {
      setError(errorMessage(verifyError, "Не удалось подтвердить код"));
    } finally {
      setSubmitting(false);
    }
  };

  const resend = async () => {
    if (resending || submitting || cooldown > 0) return;
    setError("");
    setNotice("");
    setResending(true);
    try {
      await authStore.resendCode();
      if (authStore.pending?.demo_code) setCode(authStore.pending.demo_code);
      setNotice("Новый код отправлен.");
      setCooldown(RESEND_SECONDS);
    } catch (resendError) {
      setError(errorMessage(resendError, "Не удалось отправить код"));
    } finally {
      setResending(false);
    }
  };

  return (
    <Screen safeTop maxWidth={460}>
      <View style={styles.hero}>
        <Logo size={56} />
      </View>
      <Card>
        <Eyebrow>Подтверждение почты</Eyebrow>
        <Display style={styles.title}>Введите код из письма</Display>
        <Body tone="muted">Мы отправили 6 цифр на {pending.email}. Код действует 30 минут; если письма нет — проверьте «Спам».</Body>
        {pending.demo_code ? (
          <Notice>Демонстрационный режим: код уже подставлен в поле ниже.</Notice>
        ) : null}
        <TextField
          label="Код"
          value={code}
          onChangeText={(value) => setCode(value.replace(/\D/g, "").slice(0, 6))}
          keyboardType="number-pad"
          autoComplete="one-time-code"
          textContentType="oneTimeCode"
          maxLength={6}
          onSubmitEditing={verify}
        />
        {error ? <Notice tone="error">{error}</Notice> : null}
        {notice ? <Notice>{notice}</Notice> : null}
        <Button title="Подтвердить" loading={submitting} disabled={code.length !== 6 || resending} onPress={verify} />
        <Button
          title={cooldown > 0 ? `Отправить ещё раз через ${cooldown} с` : "Отправить код ещё раз"}
          variant="secondary"
          disabled={cooldown > 0 || submitting}
          loading={resending}
          onPress={resend}
        />
        <Button title="Назад ко входу" variant="plain" onPress={() => router.replace("/login")} />
      </Card>
    </Screen>
  );
});

const styles = StyleSheet.create({
  hero: { paddingTop: space.xxl },
  title: { fontSize: 26, lineHeight: 32 },
});
