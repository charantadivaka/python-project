import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { authStorage } from "../../shared/api/authStorage";
import { registerAuthFailureHandler } from "../../shared/api/client";
import type {
  RegisterPayload,
  UpdateProfilePayload,
  UserProfile,
} from "../../shared/api/types";
import { fetchMe, loginRequest, registerRequest, updateMe } from "./api";
import { AuthContext } from "./authContextValue";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(() => authStorage.getUser());
  const [isLoading, setIsLoading] = useState<boolean>(() =>
    Boolean(authStorage.getAccessToken())
  );

  const logout = useCallback(() => {
    authStorage.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    registerAuthFailureHandler(logout);
  }, [logout]);

  useEffect(() => {
    const token = authStorage.getAccessToken();
    if (!token) {
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    fetchMe()
      .then((profile) => {
        if (!cancelled) {
          authStorage.setUser(profile);
          setUser(profile);
        }
      })
      .catch(() => {
        if (!cancelled) {
          authStorage.clear();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await loginRequest(email, password);
    authStorage.setSession(data.access, data.refresh, data.user);
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const data = await registerRequest(payload);
    authStorage.setSession(data.access, data.refresh, data.user);
    setUser(data.user);
    return data.user;
  }, []);

  const updateProfile = useCallback(async (payload: UpdateProfilePayload) => {
    const updated = await updateMe(payload);
    authStorage.setUser(updated);
    setUser(updated);
    return updated;
  }, []);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isLoading,
      login,
      register,
      logout,
      updateProfile,
    }),
    [user, isLoading, login, register, logout, updateProfile]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
