import { useState } from "react";
import { Link, useRouter } from "expo-router";
import { confirm } from "@/lib/confirm";
import { TextField } from "@/components/ui/TextField";
import { Notice } from "@/components/ui/Notice";
import { errorMessage } from "@/lib/api-client";
import Constants from "expo-constants";
import { LogOut } from "@/components/icons";
import { observer } from "mobx-react-lite";
import { StyleSheet, View } from "react-native";

import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Screen } from "@/components/ui/Screen";
import { Body, Caption, Display, Eyebrow } from "@/components/ui/Text";
import { space } from "@/constants/tokens";
import { authStore } from "@/lib/stores/rootStore";

export default observer(function AccountScreen() {
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);
  const leave = async () => {
    if (loggingOut || !(await confirm("Выйти из аккаунта?", "Вы сможете войти снова в любое время.", "Выйти"))) return;
    setLoggingOut(true);
    await authStore.logout();
    router.replace("/login");
  };
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const remove = async () => {
    setBusy(true); setError("");
    try { await authStore.deleteAccount(password); }
    catch (e) { setError(errorMessage(e, "Не удалось удалить аккаунт")); }
    finally { setBusy(false); }
  };
  return (
    <Screen safeTop maxWidth={680}>
      <View style={styles.header}>
        <Eyebrow>Аккаунт</Eyebrow>
        <Display>{authStore.username ?? "Профиль"}</Display>
      </View>

      <Card style={styles.profileCard}>
        <Logo size={36} />
        <Body tone="muted">В этом аккаунте хранятся профили ваших питомцев, записи и результаты анализов.</Body>
      </Card>

      <Button title="Выйти" variant="destructive" icon={LogOut} onPress={leave} loading={loggingOut} style={styles.logout} />
      <Link href="/privacy">Обработка персональных данных</Link>
      <Button title="Удалить аккаунт" variant="destructive" onPress={() => setConfirming(true)} />
      {confirming && <Card>
        <Body>Аккаунт, питомцы, измерения, события, корма и история анализов будут удалены без возможности восстановления в приложении. Это также прекращает обработку на основании согласия для работы аккаунта.</Body>
        <TextField label="Текущий пароль для подтверждения" value={password} onChangeText={setPassword} secureTextEntry />
        {error ? <Notice tone="error">{error}</Notice> : null}
        <Button title="Подтвердить удаление аккаунта и данных" variant="destructive" disabled={!password || busy} loading={busy} onPress={remove} />
        <Button title="Отмена" variant="plain" onPress={() => {setConfirming(false); setPassword(""); setError("");}} />
      </Card>}
      <Caption>Версия {Constants.expoConfig?.version ?? "—"}</Caption>
    </Screen>
  );
});

const styles = StyleSheet.create({
  header: { gap: space.sm },
  profileCard: { backgroundColor: "#F7DCE7", borderColor: "#F7DCE7" },
  logout: { alignSelf: "flex-start" },
});
