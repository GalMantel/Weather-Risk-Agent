import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, onUnauthorized, tokenStore } from "../api/client";
import type { User } from "../api/types";

const USER_KEY = "wra-user";

interface AuthState {
  user: User | null;
  isAdmin: boolean;
  login: (username: string, password: string) => Promise<User>;
  logout: () => void;
}

const Ctx = createContext<AuthState | null>(null);

function savedUser(): User | null {
  if (!tokenStore.get()) return null;
  try { return JSON.parse(localStorage.getItem(USER_KEY) ?? "null"); } catch { return null; }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(savedUser);

  const logout = useCallback(() => {
    tokenStore.clear();
    localStorage.removeItem(USER_KEY);
    localStorage.removeItem("weather-risk-session");
    setUser(null);
  }, []);

  useEffect(() => {
    onUnauthorized(() => { localStorage.removeItem(USER_KEY); setUser(null); });
    if (tokenStore.get()) api.me().then(setUser).catch(() => { /* 401 handler clears state */ });
    return () => onUnauthorized(null);
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const r = await api.login(username, password);
    tokenStore.set(r.token);
    localStorage.setItem(USER_KEY, JSON.stringify(r.user));
    setUser(r.user);
    return r.user;
  }, []);

  const value = useMemo(() => ({ user, isAdmin: user?.role === "admin", login, logout }), [user, login, logout]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside <AuthProvider>");
  return v;
}
