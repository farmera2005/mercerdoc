import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, ApiError, getToken, setToken } from "../api/client";
import type { User } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  applySession: (token: string, user: User) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadCurrentUser() {
      if (!getToken()) {
        setLoading(false);
        return;
      }
      try {
        const me = await api.get<User>("/auth/me");
        setUser(me);
      } catch (err) {
        if (err instanceof ApiError) setToken(null);
      } finally {
        setLoading(false);
      }
    }
    loadCurrentUser();
  }, []);

  const applySession = useCallback((token: string, sessionUser: User) => {
    setToken(token);
    setUser(sessionUser);
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.post<{ access_token: string; user: User }>("/auth/login", { email, password });
      applySession(result.access_token, result.user);
    },
    [applySession],
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, applySession, logout }),
    [user, loading, login, applySession, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export function canEdit(user: User | null): boolean {
  return user?.role === "admin" || user?.role === "editor";
}

export function isAdmin(user: User | null): boolean {
  return user?.role === "admin";
}
