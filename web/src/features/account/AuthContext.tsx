import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from 'react';
import { fetchCurrentUser, logoutUser } from '../../api/auth';

export const AUTH_TOKEN_KEY = 'intentra.auth.token';

interface AuthContextValue {
  token: string | null;
  signIn: (accessToken: string) => void;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(AUTH_TOKEN_KEY));
  const [restoring, setRestoring] = useState(Boolean(token));

  useEffect(() => {
    if (!token) {
      setRestoring(false);
      return;
    }
    let active = true;
    fetchCurrentUser(token)
      .then(() => {
        if (active) setRestoring(false);
      })
      .catch(() => {
        if (active) {
          sessionStorage.removeItem(AUTH_TOKEN_KEY);
          setToken(null);
          setRestoring(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      sessionStorage.removeItem(AUTH_TOKEN_KEY);
      setToken(null);
      setRestoring(false);
    };
    window.addEventListener('intentra:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('intentra:unauthorized', handleUnauthorized);
  }, []);

  const signIn = (accessToken: string) => {
    sessionStorage.setItem(AUTH_TOKEN_KEY, accessToken);
    setRestoring(false);
    setToken(accessToken);
  };

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      signIn,
      signOut: async () => {
        try {
          if (token) {
            await logoutUser(token);
          }
        } finally {
          sessionStorage.removeItem(AUTH_TOKEN_KEY);
          setToken(null);
        }
      },
    }),
    [token],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
}
