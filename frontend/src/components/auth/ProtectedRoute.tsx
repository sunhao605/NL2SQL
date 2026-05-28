import { Spin } from "antd";
import { useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";

import { apiClient } from "../../api/client";
import { useAuthStore } from "../../stores/authStore";

export default function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const logout = useAuthStore((s) => s.logout);
  const [verifying, setVerifying] = useState(true);
  const [valid, setValid] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      setVerifying(false);
      return;
    }
    // 调后端验证 token 是否有效
    apiClient
      .get<{ username: string }>("/api/auth/me")
      .then(() => {
        setValid(true);
      })
      .catch(() => {
        // token 无效或后端不可达时清除本地状态，避免与登录页循环重定向
        logout();
        setValid(false);
      })
      .finally(() => setVerifying(false));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (verifying) {
    return (
      <div
        style={{
          height: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <Spin size="large" fullscreen tip="验证登录状态…" />
      </div>
    );
  }

  if (!isAuthenticated() || !valid) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}
