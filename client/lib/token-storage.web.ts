// веб: защищённого хранилища у браузера нет, поэтому refresh-токен лежит в
// localStorage. Доступ к нему завёрнут в try/catch: в приватном режиме
// safari и при заблокированных данных сайта хранилище бросает исключение
// перед продом стоит перенести refresh-токен в HttpOnly-cookie
const KEY = "petcare.refresh";

export async function loadRefreshToken(): Promise<string | null> {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export async function saveRefreshToken(token: string): Promise<void> {
  try {
    localStorage.setItem(KEY, token);
  } catch {
    // сессия проживёт до перезагрузки страницы — это лучше, чем падение
  }
}

export async function clearRefreshToken(): Promise<void> {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // нечего чистить
  }
}
