import axios, { type InternalAxiosRequestConfig } from "axios";

// Same origin in every environment: Vite proxies /api during development, and
// a reverse proxy does in production.
const baseURL = "/api/v1";
const SESSION_URL = "/auth/session";

export const api = axios.create({
  baseURL,

  headers: {
    "Content-Type": "application/json",
  },

  timeout: 15000,
});

// Used for session requests, so that they bypass the interceptors below.
const sessionClient = axios.create({ baseURL, timeout: 15000 });

// The access token lives in memory only. After a page load it is obtained
// again with the HttpOnly refresh cookie, which scripts cannot read.
let accessToken: string | null = null;
let pendingRefresh: Promise<void> | null = null;
let onSessionExpired: () => void = () => {};

export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler;
}

export function isUnauthorized(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === 401;
}

function getSubject(token: string): string | null {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");

    return JSON.parse(atob(payload)).sub ?? null;
  } catch {
    return null;
  }
}

async function requestRefresh() {
  const response = await sessionClient.post<{ access_token: string }>(
    `${SESSION_URL}/refresh`,
  );
  const token = response.data.access_token;

  if (accessToken && getSubject(accessToken) !== getSubject(token)) {
    // Another tab signed in as someone else. Start over instead of mixing
    // the data of two accounts.
    accessToken = null;
    window.location.reload();
    return;
  }

  accessToken = token;
}

/** Obtain a new access token. Concurrent callers share one request. */
export function refreshSession(): Promise<void> {
  // Each refresh token works once, so tabs must take turns as well.
  pendingRefresh ??= (
    navigator.locks
      ? navigator.locks.request("sentinel-session", requestRefresh)
      : requestRefresh()
  ).finally(() => {
    pendingRefresh = null;
  });

  return pendingRefresh;
}

export async function createSession(email: string, password: string) {
  const response = await sessionClient.post<{ access_token: string }>(
    SESSION_URL,
    { email, password },
  );

  accessToken = response.data.access_token;
}

export async function endSession() {
  await sessionClient.delete(SESSION_URL);
  accessToken = null;
}

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }

  return config;
});

type RetriableConfig = InternalAxiosRequestConfig & { retried?: boolean };

api.interceptors.response.use(undefined, async (error: unknown) => {
  const config = axios.isAxiosError(error)
    ? (error.config as RetriableConfig | undefined)
    : undefined;

  if (!config || config.retried || !isUnauthorized(error)) {
    throw error;
  }

  try {
    await refreshSession();
  } catch (refreshError) {
    if (isUnauthorized(refreshError)) {
      accessToken = null;
      onSessionExpired();
    }

    throw refreshError;
  }

  config.retried = true;

  return api(config);
});
