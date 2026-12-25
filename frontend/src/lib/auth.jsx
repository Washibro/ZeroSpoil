import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, registerUnauthorizedHandler, setStoredToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(getStoredToken()));

  const logout = useCallback(() => {
    setStoredToken("");
    setUser(null);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(logout);
    const token = getStoredToken();
    if (!token) {
      setChecking(false);
      return;
    }
    api
      .me()
      .then((res) => setUser(res.user))
      .catch(() => logout())
      .finally(() => setChecking(false));
  }, [logout]);

  const setSession = useCallback((authPayload) => {
    if (authPayload?.access_token) setStoredToken(authPayload.access_token);
    setUser(authPayload?.user || null);
  }, []);

  const role = user?.role || "";
  return (
    <AuthContext.Provider
      value={{
        user,
        checking,
        setSession,
        logout,
        isAdmin: role === "admin",
        isManager: role === "manager",
        isPartner: role === "recovery_partner",
        isOps: role === "admin" || role === "manager",
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
