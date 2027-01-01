import { useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { Loader2, ShieldCheck } from "lucide-react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import { getErrorMessage } from "../lib/format";
import { card, input, primaryButton } from "../lib/styles";

const MIN_PASSWORD_LENGTH = 8;

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const location = useLocation();
  const isLogin = mode === "login";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const mutation = useMutation({
    mutationFn: () =>
      isLogin ? login(email, password) : register(email, password),
  });

  if (user) {
    return <Navigate to={location.state?.from ?? "/"} replace />;
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    mutation.mutate();
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#101318] p-4 text-[#F1F4F7]">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex items-center justify-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#65C99A]/10">
            <ShieldCheck size={21} className="text-[#65C99A]" />
          </div>
          <span className="font-semibold tracking-[0.12em]">SENTINEL</span>
        </div>

        <div className={`${card} p-6`}>
          <h1 className="text-lg font-semibold">
            {isLogin ? "Sign in" : "Create an account"}
          </h1>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="text-sm font-medium">
                Email
              </label>
              <input
                id="email"
                type="email"
                required
                autoFocus
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={`${input} mt-1.5`}
              />
            </div>

            <div>
              <label htmlFor="password" className="text-sm font-medium">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={isLogin ? undefined : MIN_PASSWORD_LENGTH}
                maxLength={128}
                autoComplete={isLogin ? "current-password" : "new-password"}
                aria-describedby={isLogin ? undefined : "password-hint"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className={`${input} mt-1.5`}
              />
              {!isLogin && (
                <p id="password-hint" className="mt-1.5 text-xs text-[#A3ADBA]">
                  At least {MIN_PASSWORD_LENGTH} characters.
                </p>
              )}
            </div>

            {mutation.isError && (
              <p role="alert" className="text-sm text-red-400">
                {getErrorMessage(mutation.error)}
              </p>
            )}

            <button
              type="submit"
              disabled={mutation.isPending}
              className={`${primaryButton} w-full`}
            >
              {mutation.isPending && (
                <Loader2 size={16} className="animate-spin" />
              )}
              {isLogin ? "Sign in" : "Create account"}
            </button>
          </form>
        </div>

        <p className="mt-5 text-center text-sm text-[#A3ADBA]">
          {isLogin ? "No account yet?" : "Already have an account?"}{" "}
          <Link
            to={isLogin ? "/register" : "/login"}
            state={location.state}
            onClick={() => mutation.reset()}
            className="font-medium text-[#65C99A] hover:text-[#8BE0B6]"
          >
            {isLogin ? "Create one" : "Sign in"}
          </Link>
        </p>
      </div>
    </main>
  );
}
