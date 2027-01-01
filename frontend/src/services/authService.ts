import { api, createSession, endSession, refreshSession } from "../lib/api";

export interface User {
  id: number;
  email: string;
}

async function getCurrentUser(): Promise<User> {
  const response = await api.get<User>("/auth/me");

  return response.data;
}

export const authService = {
  /** Continue the session of an earlier visit. */
  async restore(): Promise<User> {
    await refreshSession();

    return getCurrentUser();
  },

  async login(email: string, password: string): Promise<User> {
    await createSession(email, password);

    return getCurrentUser();
  },

  async register(email: string, password: string): Promise<User> {
    await api.post("/auth/register", { email, password });

    return authService.login(email, password);
  },

  logout: endSession,
};
