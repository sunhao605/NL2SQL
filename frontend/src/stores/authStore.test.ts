import { beforeEach, describe, expect, it, vi } from "vitest";

import * as authApiModule from "../api/auth";
import { useAuthStore } from "./authStore";

describe("authStore", () => {
  beforeEach(() => {
    useAuthStore.setState({ token: null, username: null });
    vi.restoreAllMocks();
  });

  it("accepts valid credentials and stores token", async () => {
    vi.spyOn(authApiModule.authApi, "login").mockResolvedValue({
      access_token: "test-jwt-token",
      token_type: "bearer",
      username: "admin",
    });

    const result = await useAuthStore.getState().login("admin", "changeme");
    expect(result).toBe(true);
    expect(useAuthStore.getState().isAuthenticated()).toBe(true);
    expect(useAuthStore.getState().token).toBe("test-jwt-token");
  });

  it("returns error message on wrong password", async () => {
    const { ApiError } = await import("../api/client");
    vi.spyOn(authApiModule.authApi, "login").mockRejectedValue(
      new ApiError(401, "用户名或密码错误"),
    );

    const result = await useAuthStore.getState().login("admin", "wrong");
    expect(result).toBe("用户名或密码错误");
    expect(useAuthStore.getState().isAuthenticated()).toBe(false);
  });
});
