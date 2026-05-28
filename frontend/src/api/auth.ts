import { apiClient } from "./client";
import type { LoginRequest, TokenResponse } from "./types";

export const authApi = {
  login: (body: LoginRequest): Promise<TokenResponse> =>
    apiClient.post<TokenResponse>("/api/auth/login", body),
};
