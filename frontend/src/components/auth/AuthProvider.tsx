import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";

import { AuthContext } from "../../hooks/useAuth";
import { isUnauthorized, setSessionExpiredHandler } from "../../lib/api";
import { authService, type User } from "../../services/authService";
import { ErrorState, LoadingState } from "../common/States";

export default function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();

  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">(
    "loading",
  );
  const [error, setError] = useState<unknown>(null);

  // Never show one user's cached data to the next one.
  const clearUser = useCallback(() => {
    setUser(null);
    queryClient.getQueryCache().clear();
  }, [queryClient]);

  const restore = useCallback(async () => {
    try {
      setUser(await authService.restore());
      setStatus("ready");
    } catch (restoreError) {
      if (isUnauthorized(restoreError)) {
        setStatus("ready");
      } else {
        setError(restoreError);
        setStatus("error");
      }
    }
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(clearUser);
    void restore();
  }, [clearUser, restore]);

  const value = useMemo(
    () => ({
      user,
      login: async (email: string, password: string) => {
        const nextUser = await authService.login(email, password);
        queryClient.getQueryCache().clear();
        setUser(nextUser);
      },
      register: async (email: string, password: string) => {
        const nextUser = await authService.register(email, password);
        queryClient.getQueryCache().clear();
        setUser(nextUser);
      },
      logout: async () => {
        await authService.logout();
        clearUser();
      },
    }),
    [user, clearUser, queryClient],
  );

  if (status !== "ready") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#101318] p-4">
        <div className="w-full max-w-md">
          {status === "loading" ? (
            <LoadingState label="Loading SENTINEL..." />
          ) : (
            <ErrorState
              title="SENTINEL is not available"
              error={error}
              onRetry={() => {
                setStatus("loading");
                void restore();
              }}
            />
          )}
        </div>
      </div>
    );
  }

  return <AuthContext value={value}>{children}</AuthContext>;
}
