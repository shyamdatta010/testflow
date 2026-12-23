import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  loginUser,
  logoutUser,
  refreshSession,
  registerUser,
  updateUserProfile,
  type AuthUser,
} from "../lib/authApi";

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isViewer: boolean;
  isInitializing: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    role: "tester" | "developer" | "viewer";
  }) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refresh: () => Promise<boolean>;
  updateProfile: (full_name: string) => Promise<AuthUser>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  // In-memory access token only (refresh token stays in HttpOnly cookie).
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isInitializing, setIsInitializing] = useState<boolean>(true);
  const attemptedMountRefresh = useRef(false);

  const login = useCallback(async (email: string, password: string) => {
    const data = await loginUser({ email, password });
    setAccessToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback(
    async (payload: {
      full_name: string;
      email: string;
      password: string;
      role: "tester" | "developer" | "viewer";
    }) => {
      return registerUser(payload);
    },
    [],
  );

  const logout = useCallback(async () => {
    if (accessToken) {
      try {
        await logoutUser(accessToken);
      } catch {
        // Always clear local session even if backend is offline.
      }
    }
    setAccessToken(null);
    setUser(null);
  }, [accessToken]);

  const refresh = useCallback(async () => {
    try {
      const data = await refreshSession();
      if (!data) {
        setAccessToken(null);
        setUser(null);
        return false;
      }
      setAccessToken(data.access_token);
      setUser(data.user);
      return true;
    } catch {
      setAccessToken(null);
      setUser(null);
      return false;
    }
  }, []);

  // Automatically restore session across browser reloads using HttpOnly refresh cookie.
  // Guarded with a ref so React StrictMode double-mount does not race token rotation.
  useEffect(() => {
    if (attemptedMountRefresh.current) return;
    attemptedMountRefresh.current = true;
    void refresh().finally(() => setIsInitializing(false));
  }, [refresh]);

  const updateProfile = useCallback(
    async (full_name: string) => {
      if (!accessToken) throw new Error("You must be signed in to update your profile.");
      const updated = await updateUserProfile(accessToken, { full_name });
      setUser(updated);
      return updated;
    },
    [accessToken],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isAuthenticated: Boolean(user && accessToken),
        isViewer: user?.role === "viewer",
        isInitializing,
        login,
        register,
        logout,
        refresh,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
