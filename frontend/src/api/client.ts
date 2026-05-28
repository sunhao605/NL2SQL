/**
 * 基础 HTTP 客户端
 * - 自动附加 Authorization: Bearer <token>（从 localStorage 读取 Zustand persist 状态）
 * - 统一错误处理
 */

/**
 * 开发时 vite.config.ts 已配置 /api 代理 → localhost:8000，
 * 生产构建可通过 VITE_API_URL 指定完整地址（如 https://api.example.com）。
 * 默认使用空字符串（相对路径），配合 vite proxy 使用。
 */
const BASE_URL = import.meta.env.VITE_API_URL ?? "";
const TOKEN_STORE_KEY = "smart-query-auth-token";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function getStoredToken(): string | null {
  try {
    const raw = localStorage.getItem(TOKEN_STORE_KEY);
    if (!raw) return null;
    const parsed: { state?: { token?: string | null } } = JSON.parse(raw);
    return parsed?.state?.token ?? null;
  } catch {
    return null;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...init, headers });

  if (res.status === 204) return undefined as T;

  if (!res.ok) {
    if (res.status === 401) _on401?.();
    let message = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      message = body?.detail ?? message;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, message);
  }

  return res.json() as Promise<T>;
}

export const apiClient = {
  get: <T>(path: string): Promise<T> => request<T>(path),
  post: <T>(path: string, body?: unknown): Promise<T> =>
    request<T>(path, { method: "POST", body: JSON.stringify(body) }),
  patch: <T>(path: string, body?: unknown): Promise<T> =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: (path: string): Promise<void> =>
    request<void>(path, { method: "DELETE" }),
};

/** 全局 401 处理钩子，由 AppRoutes 注册，防止循环依赖 */
let _on401: (() => void) | undefined;
export const registerOn401 = (handler: () => void): void => {
  _on401 = handler;
};

/**
 * 用于 SSE 流式接口：返回已经通过鉴权的 Response，由调用方自行处理 ReadableStream。
 * @param signal 可选 AbortSignal，用于中断流请求
 */
export async function streamRequest(
  path: string,
  body: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok) {
    if (res.status === 401) _on401?.();
    let message = `HTTP ${res.status}`;
    try {
      const body2 = await res.json();
      message = body2?.detail ?? message;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, message);
  }
  return res;
}
