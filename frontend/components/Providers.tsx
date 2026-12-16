"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, getToken, setToken } from "@/lib/api";
import type { UserProfile } from "@/types";

interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant?: "info" | "success" | "warning" | "error";
}

interface AppContextValue {
  user: UserProfile | null;
  loadingAuth: boolean;
  theme: "dark" | "light";
  toggleTheme: () => void;
  refreshUser: () => Promise<void>;
  loginWithCredentials: (email: string, password: string) => Promise<UserProfile>;
  logout: () => void;
  pushToast: (toast: Omit<ToastItem, "id">) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function Providers({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((toast: Omit<ToastItem, "id">) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { ...toast, id }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  useEffect(() => {
    const savedTheme = typeof window !== "undefined" ? (localStorage.getItem("sparelink_theme") as "dark" | "light" | null) : null;
    const initial = savedTheme || "dark";
    setTheme(initial);
    document.documentElement.classList.toggle("dark", initial === "dark");
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      localStorage.setItem("sparelink_theme", next);
      document.documentElement.classList.toggle("dark", next === "dark");
      return next;
    });
  }, []);

  const refreshUser = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setLoadingAuth(false);
      return;
    }
    try {
      const profile = await apiFetch<UserProfile>("/api/auth/me");
      setUser(profile);
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      setLoadingAuth(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const loginWithCredentials = useCallback(async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: UserProfile }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        user,
        loadingAuth,
        theme,
        toggleTheme,
        refreshUser,
        loginWithCredentials,
        logout,
        pushToast,
      }}
    >
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`pointer-events-auto rounded-lg border px-4 py-3 shadow-lg text-sm backdrop-blur ${
              t.variant === "error"
                ? "bg-red-950/95 border-red-500/50 text-red-100"
                : t.variant === "warning"
                ? "bg-amber-950/95 border-amber-500/50 text-amber-100"
                : t.variant === "success"
                ? "bg-emerald-950/95 border-emerald-500/50 text-emerald-100"
                : "bg-slate-900/95 border-blue-500/40 text-slate-100"
            }`}
          >
            <div className="font-semibold">{t.title}</div>
            {t.description && <div className="text-xs opacity-85 mt-0.5">{t.description}</div>}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within Providers");
  return ctx;
}
