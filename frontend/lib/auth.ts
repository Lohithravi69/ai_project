const ACCESS_KEY = 'aidev_access_token';
const REFRESH_KEY = 'aidev_refresh_token';
const USER_KEY = 'aidev_user';
const API_KEY = 'aidev_api_key';

export interface AuthUser {
  id: string;
  username: string;
  role: string;
}

const hasWindow = typeof window !== 'undefined';

export function saveTokens(accessToken: string, refreshToken: string, user: AuthUser) {
  if (!hasWindow) return;
  localStorage.setItem(ACCESS_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  window.dispatchEvent(new Event('aidev_auth_changed'));
}

export function clearTokens() {
  if (!hasWindow) return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new Event('aidev_auth_changed'));
}

export function getAccessToken(): string | null {
  if (!hasWindow) return null;
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (!hasWindow) return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function getStoredUser(): AuthUser | null {
  if (!hasWindow) return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function saveApiKey(apiKey: string) {
  if (!hasWindow) return;
  localStorage.setItem(API_KEY, apiKey);
  window.dispatchEvent(new Event('aidev_auth_changed'));
}

export function getApiKey(): string | null {
  if (!hasWindow) return null;
  return localStorage.getItem(API_KEY) ?? process.env.NEXT_PUBLIC_API_KEY ?? null;
}

export function clearApiKey() {
  if (!hasWindow) return;
  localStorage.removeItem(API_KEY);
  window.dispatchEvent(new Event('aidev_auth_changed'));
}

export function isAuthenticated(): boolean {
  return Boolean(getAccessToken() && getRefreshToken()) || Boolean(getApiKey());
}
