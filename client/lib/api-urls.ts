export const PRODUCTION_API_URL = "https://pets.fufiq.com";
export const PRODUCTION_API_FALLBACK_URL = "https://api.fufiq.com/lapa";

function publicHttpsUrl(value: string | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    const host = url.hostname.toLowerCase();
    if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash) return null;
    if (host === "localhost" || host.endsWith(".localhost") || host.endsWith(".local") || host.includes(":")) return null;
    if (/^(?:0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)/.test(host)) return null;
    return value.replace(/\/+$/, "");
  } catch {
    return null;
  }
}

export function resolveApiUrls(platform: string, development: boolean, primary?: string, fallback?: string): string[] {
  // устанавливаемая веб-версия всегда обращается к своему домену, в том числе при открытии через
  // другой адрес. Локальный .env не может сломать продовую веб-сборку
  if (platform === "web" && !development) return [""];
  const urls = development
    ? [primary || (platform === "web" ? "" : PRODUCTION_API_URL), fallback]
    : [publicHttpsUrl(primary) || PRODUCTION_API_URL, publicHttpsUrl(fallback) || PRODUCTION_API_FALLBACK_URL];
  return [...new Set(urls.filter((url): url is string => url !== undefined))];
}
