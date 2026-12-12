import {
  createContext,
  useState,
  useEffect,
  useCallback,
  useRef,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import * as authApi from "../../api/auth";
import type { AccountUsage, AuthAccount, AuthUser } from "../../types";
import { useToast } from "../common/Toast";
import { useI18n } from "../../i18n";

export type SignupOutcome =
  | { ok: true; needsVerification: true; userId: number; email: string }
  | { ok: true; needsVerification?: false }
  | { ok: false; error?: string };

export type LoginOutcome =
  | { ok: true }
  | { ok: false; error?: string; userId?: number; email?: string };

export interface AuthContextValue {
  isAuthenticated: boolean;
  isLoading: boolean;
  isAdmin: boolean;
  user: AuthUser | null;
  account: AuthAccount | null;
  usage: AccountUsage | null;
  login: (email: string, password: string) => Promise<LoginOutcome>;
  signup: (email: string, password: string, name?: string, locale?: string) => Promise<SignupOutcome>;
  verifyEmail: (userId: number, code: string) => Promise<boolean>;
  applyAuthPayload: (payload: authApi.AuthPayload) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue>({
  isAuthenticated: false,
  isLoading: true,
  isAdmin: false,
  user: null,
  account: null,
  usage: null,
  login: async () => ({ ok: false }),
  signup: async () => ({ ok: false }),
  verifyEmail: async () => false,
  applyAuthPayload: async () => {},
  logout: async () => {},
  refresh: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [isLoading, setIsLoading] = useState(true);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [account, setAccount] = useState<AuthAccount | null>(null);
  const [usage, setUsage] = useState<AccountUsage | null>(null);
  const userRef = useRef<AuthUser | null>(null);
  useEffect(() => {
    userRef.current = user;
  }, [user]);

  const applyPayload = useCallback((payload: authApi.AuthPayload | { authenticated: false }) => {
    if (!payload.authenticated) {
      setUser(null);
      setAccount(null);
      setUsage(null);
      return;
    }
    setUser(payload.user);
    setAccount(payload.account);
    setUsage(payload.usage);
  }, []);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      applyPayload(await authApi.getMe());
    } finally {
      setIsLoading(false);
    }
  }, [applyPayload]);

  const toast = useToast();
  const { t } = useI18n();

  // Listen for 401 events from apiFetch
  useEffect(() => {
    const handler = () => {
      const wasAuthed = userRef.current != null;
      setUser(null);
      setAccount(null);
      setUsage(null);
      queryClient.cancelQueries();
      if (wasAuthed) {
        toast.error(t("common.sessionExpired"), {
          action: {
            label: t("toast.signInAgain"),
            onClick: () => {
              window.location.href = "/login";
            },
          },
        });
      }
    };
    window.addEventListener("opencmo:unauthorized", handler);
    return () => window.removeEventListener("opencmo:unauthorized", handler);
  }, [queryClient, t, toast]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const applyAuthPayload = useCallback(
    async (payload: authApi.AuthPayload) => {
      applyPayload(payload);
      await queryClient.invalidateQueries();
    },
    [applyPayload, queryClient],
  );

  const login = useCallback(
    async (email: string, password: string): Promise<LoginOutcome> => {
      try {
        const payload = await authApi.login({ email, password });
        applyPayload(payload);
        await queryClient.invalidateQueries();
        return { ok: true };
      } catch (err) {
        const apiErr = err as {
          errorCode?: string;
          message?: string;
          payload?: { user_id?: number; email?: string; error?: string };
        };
        const code = apiErr?.errorCode ?? apiErr?.payload?.error ?? apiErr?.message ?? "";
        if (code === "email_not_verified") {
          return {
            ok: false,
            error: "email_not_verified",
            userId: apiErr.payload?.user_id,
            email: apiErr.payload?.email,
          };
        }
        return { ok: false, error: code || apiErr?.message };
      }
    },
    [applyPayload, queryClient],
  );

  const signup = useCallback(
    async (email: string, password: string, name?: string, locale?: string): Promise<SignupOutcome> => {
      try {
        const payload = await authApi.signup({ email, password, name, locale });
        if ("authenticated" in payload && payload.authenticated) {
          applyPayload(payload);
          await queryClient.invalidateQueries();
          return { ok: true };
        }
        if ("needs_verification" in payload && payload.needs_verification) {
          return {
            ok: true,
            needsVerification: true,
            userId: payload.user_id,
            email: payload.email,
          };
        }
        // Legacy fallback: server may still return an AuthPayload shape.
        return { ok: false, error: "unexpected_response" };
      } catch (err) {
        const apiErr = err as {
          errorCode?: string;
          message?: string;
          payload?: { error?: string };
        };
        return { ok: false, error: apiErr?.errorCode ?? apiErr?.payload?.error ?? apiErr?.message };
      }
    },
    [applyPayload, queryClient],
  );

  const verifyEmail = useCallback(
    async (userId: number, code: string) => {
      try {
        const payload = await authApi.verifyEmail({ user_id: userId, code });
        applyPayload(payload);
        await queryClient.invalidateQueries();
        return true;
      } catch {
        return false;
      }
    },
    [applyPayload, queryClient],
  );

  const logout = useCallback(async () => {
    await authApi.logout().catch(() => undefined);
    localStorage.removeItem("opencmo_token");
    setUser(null);
    setAccount(null);
    setUsage(null);
    queryClient.clear();
  }, [queryClient]);

  const isAuthenticated = !!user;
  const isAdmin = user?.role === "admin";

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated,
        isLoading,
        isAdmin,
        user,
        account,
        usage,
        login,
        signup,
        verifyEmail,
        applyAuthPayload,
        logout,
        refresh,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
