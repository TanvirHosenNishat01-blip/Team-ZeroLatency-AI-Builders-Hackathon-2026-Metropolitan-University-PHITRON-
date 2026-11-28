import { createContext, useContext, useMemo, useState } from "react";
import { api } from "./api";

export type Session = {
  token: string;
  email: string;
  full_name: string;
  role: "payment_ops" | "fraud_analyst" | "ml_engineer";
};

type AuthValue = {
  session: Session | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthValue | null>(null);
const KEY = "fp_session";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => {
    const raw = sessionStorage.getItem(KEY);
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw) as Session;
      sessionStorage.setItem("fp_token", parsed.token);
      return parsed;
    } catch {
      return null;
    }
  });

  const value = useMemo<AuthValue>(
    () => ({
      session,
      login: async (email, password) => {
        const result = await api<{ access_token: string; email: string; full_name: string; role: Session["role"] }>(
          "/api/v1/auth/login",
          { method: "POST", body: JSON.stringify({ email, password }) },
        );
        const next = { token: result.access_token, email: result.email, full_name: result.full_name, role: result.role };
        sessionStorage.setItem("fp_token", next.token);
        sessionStorage.setItem(KEY, JSON.stringify(next));
        setSession(next);
      },
      logout: () => {
        sessionStorage.removeItem("fp_token");
        sessionStorage.removeItem(KEY);
        setSession(null);
      },
    }),
    [session],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider missing");
  return value;
}
