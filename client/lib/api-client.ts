import { extractErrorMessage } from "@/lib/api-errors";
import { Platform } from "react-native";

import { resolveApiUrls } from "@/lib/api-urls";

// клиент для обращения к серверу: короткий access-токен в памяти, а при 401
// один раз пробуем обновить его refresh-токеном и повторяем запрос
//
// запасной адрес (EXPO_PUBLIC_API_FALLBACK_URL): если основной не отвечает
// на уровне сети — например, новая DNS-запись ещё не дошла до резолвера
// телефона, — запрос уходит туда, и дальше в этой сессии используется он
const API_URLS = resolveApiUrls(
  Platform.OS,
  __DEV__,
  process.env.EXPO_PUBLIC_API_URL,
  process.env.EXPO_PUBLIC_API_FALLBACK_URL,
);

export class ApiError extends Error {
  status: number;
  // тело ответа сервера — например, verification_required при входе
  data: Record<string, unknown>;
  constructor(message: string, status: number, data: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

interface AuthSource {
  accessToken: string | null;
  tryRefresh: () => Promise<boolean>;
}

type RequestOptions = { auth?: boolean; timeoutMs?: number };

class ApiClient {
  private authSource: AuthSource | null = null;
  private activeUrl = 0;

  setAuthSource(source: AuthSource) {
    this.authSource = source;
  }

  async request<T>(method: string, path: string, body?: unknown, options: RequestOptions = {}, retried = false): Promise<T> {
    const { auth = true, timeoutMs = 15000 } = options;
    const isForm = typeof FormData !== "undefined" && body instanceof FormData;
    const headers: Record<string, string> = { Accept: "application/json" };
    // для FormData заголовок ставит сам fetch — вместе с boundary
    if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
    if (auth && this.authSource?.accessToken) {
      headers.Authorization = `Bearer ${this.authSource.accessToken}`;
    }

    const res = await this.fetchWithFallback(path, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    }, timeoutMs);

    if (res.status === 401 && auth && !retried && this.authSource) {
      if (await this.authSource.tryRefresh()) {
        return this.request<T>(method, path, body, options, true);
      }
    }

    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new ApiError(extractErrorMessage(data, res.status, method), res.status, data as Record<string, unknown>);
    }

    if (res.status === 204) return undefined as T;
    return res.json();
  }

  private async fetchWithFallback(path: string, init: RequestInit, timeoutMs: number): Promise<Response> {
    for (let attempt = 0; attempt < API_URLS.length; attempt++) {
      const index = (this.activeUrl + attempt) % API_URLS.length;
      // таймаут с запасом на мобильную сеть: обрыв по нашему же таймеру не
      // должен выглядеть как «сервер отказал»
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetch(`${API_URLS[index]}${path}`, { ...init, signal: controller.signal });
        this.activeUrl = index;
        return res;
      } catch (error) {
        // настоящая причина — в лог (adb logcat): под «нет связи» однажды
        // пряталась ошибка упаковки FormData, а не сеть
        console.warn(`[api] ${init.method} ${API_URLS[index]}${path}:`, error);
        // по таймауту на другой адрес не идём: сервер мог уже принять запрос,
        // и повтор создал бы дубликат. Переключаемся только при ошибке
        // соединения (DNS, отказ), когда до сервера запрос не дошёл
        if (controller.signal.aborted) break;
      } finally {
        clearTimeout(timeout);
      }
    }
    throw new ApiError("Нет связи с сервером. Проверьте интернет и попробуйте снова.", 0);
  }

  get<T>(path: string, options?: RequestOptions) {
    return this.request<T>("GET", path, undefined, options);
  }
  post<T>(path: string, body?: unknown, options?: RequestOptions) {
    return this.request<T>("POST", path, body, options);
  }
  put<T>(path: string, body?: unknown, options?: RequestOptions) {
    return this.request<T>("PUT", path, body, options);
  }
  delete<T>(path: string, options?: RequestOptions) {
    return this.request<T>("DELETE", path, undefined, options);
  }
}

export function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

export const apiClient = new ApiClient();
