import { create } from "zustand";
import { persist } from "zustand/middleware";

import { authApi } from "../api/auth";
import { ApiError } from "../api/client";

const TOKEN_KEY = "smart-query-auth-token";

interface AuthState {
  token: string | null;
  username: string | null;
  /** 调用后端 POST /api/auth/login；成功返回 true，失败返回错误消息 */
  login: (username: string, password: string) => Promise<true | string>;
  logout: () => void;
  isAuthenticated: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      token: null,
      username: null,

      login: async (username, password) => {
        try {
          const res = await authApi.login({ username, password });
          // 后端返回: { access_token, token_type, username }
          set({ token: res.access_token, username: res.username });
          return true;
        } catch (err) {
          if (err instanceof ApiError) {
            if (err.status === 401) return "用户名或密码错误";
            return `登录失败（${err.status}）：${err.message}`;
          }
          return "网络错误，无法连接后端服务";
        }
      },

      logout: () => set({ token: null, username: null }),

      isAuthenticated: () => Boolean(get().token),
    }),
    { name: TOKEN_KEY },
  ),
);
