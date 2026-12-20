import { makeAutoObservable, runInAction } from "mobx";

import { api } from "@/lib/api";
import { ApiError, apiClient } from "@/lib/api-client";
import { clearRefreshToken, loadRefreshToken, saveRefreshToken } from "@/lib/token-storage";
import type { PendingVerification, Session } from "@/lib/types";

// access-токен живёт 15 минут и хранится только в памяти; refresh — в
// защищённом хранилище (token-storage). При старте восстанавливаем сессию
// обменом refresh на свежую пару
export class AuthStore {
  loading = true;
  accessToken: string | null = null;
  username: string | null = null;
  // аккаунт создан, но почта не подтверждена — экран ввода кода
  pending: PendingVerification | null = null;
  private refreshToken: string | null = null;
  // сервер ротирует refresh-токен и гасит старый. Два параллельных 401 не
  // должны обменивать один и тот же токен дважды — второй ждёт первого
  private refreshPromise: Promise<boolean> | null = null;

  constructor() {
    makeAutoObservable<AuthStore, "refreshToken" | "refreshPromise">(this, { refreshToken: false, refreshPromise: false });
    apiClient.setAuthSource(this);
  }

  get isAuthenticated() {
    return this.accessToken !== null;
  }

  async hydrate() {
    const stored = await loadRefreshToken();
    if (stored) {
      this.refreshToken = stored;
      if (await this.tryRefresh()) {
        try {
          const me = await api.me();
          runInAction(() => (this.username = me.username));
        } catch {
          // имя подтянется позже — для входа достаточно токена
        }
      }
    }
    runInAction(() => (this.loading = false));
  }

  /** true — вошли; false — почта не подтверждена, нужен код (см. pending) */
  async login(username: string, password: string): Promise<boolean> {
    try {
      await this.startSession(await api.login(username, password));
      return true;
    } catch (error) {
      if (error instanceof ApiError && error.data.verification_required) {
        runInAction(() => (this.pending = error.data as unknown as PendingVerification));
        return false;
      }
      throw error;
    }
  }

  async register(username: string, email: string, password: string, consentVersion: string) {
    const pending = await api.register(username, email, password, consentVersion);
    runInAction(() => (this.pending = pending));
  }

  async verifyEmail(code: string) {
    if (!this.pending) throw new Error("Сначала зарегистрируйтесь или войдите.");
    const session = await api.verifyEmail(this.pending.username, code);
    runInAction(() => (this.pending = null));
    await this.startSession(session);
  }

  async resendCode() {
    if (!this.pending) return;
    const response = await api.resendCode(this.pending.username);
    if (response.demo_code) {
      runInAction(() => {
        if (this.pending) this.pending.demo_code = response.demo_code;
      });
    }
  }

  async deleteAccount(password: string) {
    await api.deleteAccount(password);
    await this.endSession();
  }

  async logout() {
    const token = this.refreshToken;
    await this.endSession();
    if (token) {
      // гасим refresh на сервере, но выход не ждёт сети
      api.logout(token).catch(() => undefined);
    }
  }

  tryRefresh = (): Promise<boolean> => {
    if (!this.refreshPromise) {
      this.refreshPromise = this.doRefresh().finally(() => {
        this.refreshPromise = null;
      });
    }
    return this.refreshPromise;
  };

  private async doRefresh(): Promise<boolean> {
    if (!this.refreshToken) return false;
    try {
      const pair = await api.refresh(this.refreshToken);
      this.refreshToken = pair.refresh;
      await saveRefreshToken(pair.refresh);
      runInAction(() => (this.accessToken = pair.access));
      return true;
    } catch (error) {
      // разлогиниваем только если сервер явно отверг токен. Обрыв сети
      // (status 0) — не повод выкидывать человека из приложения
      if (error instanceof ApiError && error.status !== 0) {
        await this.endSession();
      }
      return false;
    }
  }

  private async startSession(session: Session) {
    this.refreshToken = session.refresh;
    await saveRefreshToken(session.refresh);
    runInAction(() => {
      this.accessToken = session.access;
      this.username = session.username;
    });
  }

  private async endSession() {
    this.refreshToken = null;
    await clearRefreshToken();
    runInAction(() => {
      this.accessToken = null;
      this.username = null;
    });
  }
}
