import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import * as authApi from "./api";
import { AuthProvider } from "./AuthContext";

function renderWithRouter(initialPath: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Frontend Auth & Protected Routes", () => {
  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("redirects unauthenticated customer visiting /book to /login", async () => {
    renderWithRouter("/book");
    expect(
      await screen.findByRole("heading", { name: /Sign In/i })
    ).toBeInTheDocument();
  });

  it("blocks CUSTOMER role from visiting /admin", async () => {
    const customerUser = {
      id: "u1",
      email: "cust@example.com",
      full_name: "Customer User",
      phone_number: "+15551234567",
      role: "CUSTOMER" as const,
      timezone: "UTC",
      email_notifications_enabled: true,
      sms_notifications_enabled: true,
      created_at: "2026-12-21T00:00:00Z",
    };
    authStorage.setSession("fake-access", "fake-refresh", customerUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(customerUser);

    renderWithRouter("/admin");
    expect(
      await screen.findByRole("heading", { name: /Access Denied/i })
    ).toBeInTheDocument();
  });

  it("validates login form and logs in successfully", async () => {
    const loginSpy = vi.spyOn(authApi, "loginRequest").mockResolvedValue({
      access: "acc-1",
      refresh: "ref-1",
      user: {
        id: "u1",
        email: "cust@example.com",
        full_name: "Jane Doe",
        phone_number: "+15551234567",
        role: "CUSTOMER",
        timezone: "UTC",
        email_notifications_enabled: true,
        sms_notifications_enabled: true,
        created_at: "2026-12-21T00:00:00Z",
      },
    });

    renderWithRouter("/login");

    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));
    expect(
      await screen.findByText(/Please enter both email and password/i)
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "cust@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: "StrongPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith(
        "cust@example.com",
        "StrongPassword123!"
      );
    });
    expect(await screen.findByText("Jane Doe")).toBeInTheDocument();
  });

  it("validates matching passwords on registration", async () => {
    const regSpy = vi.spyOn(authApi, "registerRequest");
    renderWithRouter("/register");

    fireEvent.change(screen.getByLabelText(/Full Name/i), {
      target: { value: "Jane Doe" },
    });
    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "jane@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password$/i), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), {
      target: { value: "DifferentPass!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    expect(
      await screen.findByText(/Passwords do not match/i)
    ).toBeInTheDocument();
    expect(regSpy).not.toHaveBeenCalled();
  });
});
