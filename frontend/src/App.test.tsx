import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as clientModule from "./api/client";
import AppRoutes from "./AppRoutes";
import { useAuthStore } from "./stores/authStore";

// Mock apiClient.get 用于 /api/auth/me 验证
const mockGet = vi.fn();
vi.spyOn(clientModule, "apiClient", "get").mockReturnValue({
  get: mockGet,
} as unknown as typeof clientModule.apiClient);

describe("App routing", () => {
  beforeEach(() => {
    useAuthStore.setState({ token: null, username: null });
    localStorage.clear();
    mockGet.mockReset();
  });

  it("redirects unauthenticated users to login", () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "智能问数平台" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /登\s*录/ })).toBeInTheDocument();
  });

  it("shows main layout when authenticated", async () => {
    mockGet.mockResolvedValueOnce({ username: "admin" });
    useAuthStore.setState({ token: "test-token", username: "admin" });
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    // 等待 token 验证完成，spinner 消失
    await waitFor(() =>
      expect(screen.queryByRole("status")).not.toBeInTheDocument(),
    );
    expect(screen.getByText("新建")).toBeInTheDocument();
    expect(screen.getByText("NL2SQL")).toBeInTheDocument();
  });
});
