import * as SecureStore from "expo-secure-store";

// телефон: refresh-токен в системном хранилище ключей (Keychain/Keystore)
// веб-реализация — token-storage.web.ts
const KEY = "petcare.refresh";

export async function loadRefreshToken(): Promise<string | null> {
  return SecureStore.getItemAsync(KEY);
}

export async function saveRefreshToken(token: string): Promise<void> {
  await SecureStore.setItemAsync(KEY, token);
}

export async function clearRefreshToken(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY);
}
