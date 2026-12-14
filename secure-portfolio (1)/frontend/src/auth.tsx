import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, ApiError, type LoginResult, type Me } from "./api";

type Welcome = { name: string; loginAt: string };
type AuthState = {
  me: Me | null;
  loading: boolean;
  welcome: Welcome | null;
  dismissWelcome: () => void;
  refresh: () => Promise<void>;
  login: (identifier: string, password: string) => Promise<void>;
  signup: (v: { display_name: string; email: string; username: string; password: string; confirm_password: string }) => Promise<void>;
  logout: () => Promise<void>;
};

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [welcome, setWelcome] = useState<Welcome | null>(null);

  const refresh = useCallback(async () => {
    try {
      setMe(await api<Me>("/account/me"));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setMe(null);
      else setMe(null);
    }
  }, []);

  useEffect(() => {
    void refresh().finally(() => setLoading(false));
  }, [refresh]);

  const login = useCallback(
    async (identifier: string, password: string) => {
      const res = await api<LoginResult>("/auth/login", { json: { identifier, password } });
      // Name and time come from the server response, never from user input.
      setWelcome({ name: res.user.display_name, loginAt: res.login_at });
      await refresh();
    },
    [refresh],
  );

  const signup = useCallback<AuthState["signup"]>(async (v) => {
    await api("/auth/signup", { json: v });
  }, []);

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST", json: {} });
    } finally {
      setMe(null);
      setWelcome(null);
    }
  }, []);

  const value = useMemo(
    () => ({ me, loading, welcome, dismissWelcome: () => setWelcome(null), refresh, login, signup, logout }),
    [me, loading, welcome, refresh, login, signup, logout],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside AuthProvider");
  return v;
}
