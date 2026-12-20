import { Link } from "expo-router";
import { useEffect, useState } from "react";

import { Eye, EyeOff } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Title } from "@/components/ui/Text";
import { TextField } from "@/components/ui/TextField";
import { apiClient, errorMessage } from "@/lib/api-client";
import { useTheme } from "@/lib/theme";

export default function ForgotPasswordScreen() {
  const theme = useTheme();
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [resendAt, setResendAt] = useState(0);
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    if (step !== "confirm") return;
    const tick = () => setSeconds(Math.max(0, Math.ceil((resendAt - Date.now()) / 1000)));
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [resendAt, step]);

  async function sendCode() {
    await apiClient.post("/api/auth/password-reset/", { email: email.trim() }, { auth: false });
    setCode("");
    setResendAt(Date.now() + 60000);
    setSeconds(60);
    setStep("confirm");
  }

  async function submit(resend = false) {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (step === "request" || resend) {
        await sendCode();
        if (resend) setNotice("Если почта зарегистрирована, новый код отправлен");
      } else {
        await apiClient.post("/api/auth/password-reset/confirm/", { email: email.trim(), code, password }, { auth: false });
        setPassword("");
        setCode("");
        setStep("done");
      }
    } catch (failure) {
      setError(errorMessage(failure, "Не удалось восстановить пароль"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen safeTop maxWidth={500}>
      <Card>
        <Title>{step === "done" ? "Пароль изменён" : "Восстановление пароля"}</Title>
        {step === "request" ? <>
          <Body>Укажите почту, с которой регистрировались</Body>
          <TextField label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" autoCorrect={false}
            keyboardType="email-address" autoComplete="email" editable={!busy} />
        </> : step === "confirm" ? <>
          <Body>Если {email.trim()} зарегистрирована, мы отправили код из 6 цифр</Body>
          <TextField label="Код из письма" value={code} onChangeText={(value) => setCode(value.replace(/[^0-9]/g, "").slice(0, 6))}
            keyboardType="number-pad" maxLength={6} autoComplete="one-time-code" textContentType="oneTimeCode"
            autoCorrect={false} editable={!busy} />
          <Caption>Код действует 10 минут</Caption>
          <TextField label="Новый пароль" value={password} onChangeText={setPassword} secureTextEntry={!visible}
            trailingIcon={visible ? EyeOff : Eye} trailingLabel={visible ? "Скрыть пароль" : "Показать пароль"}
            onTrailingPress={() => setVisible(!visible)} autoComplete="new-password" editable={!busy} hint="Не короче 8 символов" />
        </> : <Body>Войдите с новым паролем. Вместо логина можно указать почту</Body>}
        {error ? <Notice tone="error">{error}</Notice> : null}
        {notice ? <Notice>{notice}</Notice> : null}
        {step !== "done" ? <Button title={step === "request" ? "Получить код" : "Сохранить новый пароль"}
          loading={busy} disabled={step === "request" ? !email.trim() : code.length !== 6 || password.length < 8}
          onPress={() => void submit()} /> : null}
        {step === "confirm" ? <>
          <Button title={seconds ? `Отправить повторно через ${seconds} с` : "Отправить код повторно"}
            variant="plain" disabled={busy || seconds > 0} onPress={() => void submit(true)} />
          <Button title="Изменить почту" variant="plain" disabled={busy}
            onPress={() => { setStep("request"); setCode(""); setError(""); setNotice(""); }} />
        </> : null}
        <Link href="/login" replace style={{ color: theme.text }}>Вернуться ко входу</Link>
      </Card>
    </Screen>
  );
}
