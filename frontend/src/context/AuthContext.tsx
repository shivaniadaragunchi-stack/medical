import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  api,
  getStoredSession,
  persistSession,
  refreshActiveSession,
  subscribeSession,
  type AuthSession,
  type UserRole,
} from "@/lib/api";

interface AuthContextValue {
  session: AuthSession | null;
  isInitializing: boolean;
  isLoggingOut: boolean;
  setSession: (next: AuthSession | null) => void;
  logout: (allSessions?: boolean) => Promise<void>;
  refreshNow: () => Promise<AuthSession | null>;
  hasRole: (...roles: UserRole[]) => boolean;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSessionState] = useState<AuthSession | null>(
    getStoredSession
  );
  const [isInitializing, setIsInitializing] = useState<boolean>(
    () => getStoredSession() !== null
  );
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  useEffect(() => {
    return subscribeSession((next) => {
      setSessionState(next);
      if (!next) {
        queryClient.clear();
      }
    });
  }, [queryClient]);

  // Verify stored session on startup against FastAPI /auth/me (and refresh if expired)
  useEffect(() => {
    const existing = getStoredSession();
    if (!existing) {
      setIsInitializing(false);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const me = await api.getMe();
        if (!cancelled) {
          const latest = getStoredSession();
          if (latest) {
            persistSession({
              ...latest,
              user: me.user,
              clinic: me.clinic,
              permissions: me.permissions,
            });
          }
        }
      } catch {
        if (!cancelled) {
          persistSession(null);
        }
      } finally {
        if (!cancelled) {
          setIsInitializing(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  // Periodic background check to refresh tokens before access token expires
  useEffect(() => {
    if (!session?.expires_at || !session.refresh_token) return;
    const interval = window.setInterval(() => {
      const expMs = Date.parse(session.expires_at);
      if (!Number.isNaN(expMs) && expMs - Date.now() < 90_000) {
        void refreshActiveSession();
      }
    }, 30_000);
    return () => window.clearInterval(interval);
  }, [session?.expires_at, session?.refresh_token]);

  const setSession = (next: AuthSession | null) => {
    persistSession(next);
    queryClient.clear();
  };

  const logout = async (allSessions = false) => {
    setIsLoggingOut(true);
    const current = getStoredSession();
    try {
      if (current?.access_token) {
        await api.logout({
          refresh_token: current.refresh_token,
          all_sessions: allSessions,
        });
      }
    } catch {
      // Clear local session even if server already expired/revoked the token
    } finally {
      persistSession(null);
      queryClient.clear();
      setIsLoggingOut(false);
    }
  };

  const refreshNow = () => refreshActiveSession();

  const hasRole = (...roles: UserRole[]) =>
    session ? roles.includes(session.user.role) : false;

  const hasPermission = (permission: string) =>
    session ? (session.permissions ?? []).includes(permission) : false;

  return (
    <AuthContext.Provider
      value={{
        session,
        isInitializing,
        isLoggingOut,
        setSession,
        logout,
        refreshNow,
        hasRole,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
