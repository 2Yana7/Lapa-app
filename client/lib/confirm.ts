import { Alert } from "react-native";

// подтверждение опасного действия. На телефоне — системный Alert,
// в вебе — window.confirm (confirm.web.ts): Alert с кнопками в RN Web не работает
export function confirm(title: string, message: string, actionLabel: string): Promise<boolean> {
  return new Promise((resolve) => {
    Alert.alert(title, message, [
      { text: "Отмена", style: "cancel", onPress: () => resolve(false) },
      { text: actionLabel, style: "destructive", onPress: () => resolve(true) },
    ]);
  });
}
