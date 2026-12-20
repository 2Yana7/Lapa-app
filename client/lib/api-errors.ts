// сообщения формы используются только для запросов с введёнными данными
export function extractErrorMessage(data: unknown, status: number, method = "POST"): string {
  if (status >= 500) return "Ошибка сервера. Не удалось загрузить данные. Попробуйте ещё раз.";
  if (status === 429) return "Слишком много запросов. Попробуйте позже.";
  if (data && typeof data === "object") {
    const fields = data as Record<string, unknown>;
    if (typeof fields.detail === "string") return fields.detail;
    for (const value of Object.values(fields)) {
      if (typeof value === "string") return value;
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }
  }
  return method === "GET"
    ? "Не удалось загрузить данные. Попробуйте ещё раз."
    : "Не удалось выполнить запрос. Попробуйте ещё раз.";
}
