import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import * as adminApi from "../admin/api";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as notificationsApi from "./api";

function renderAppAt(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("Notification Audit Views", () => {
  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("displays recent Email/SMS notifications on ProfilePage", async () => {
    const customer = {
      id: "c-1",
      email: "cust@example.com",
      full_name: "Jane Customer",
      phone_number: "+15551234567",
      role: "CUSTOMER" as const,
      timezone: "America/New_York",
      email_notifications_enabled: true,
      sms_notifications_enabled: true,
      created_at: "2026-12-21T00:00:00Z",
    };
    authStorage.setSession("acc", "ref", customer);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(customer);
    vi.spyOn(notificationsApi, "fetchMyNotifications").mockResolvedValue([
      {
        id: "n-1",
        channel: "SMS",
        event_type: "BOOKING_CONFIRMED",
        recipient_address: "+15551234567",
        subject: "",
        body: "Your General Consultation is confirmed (APT-123456).",
        status: "SENT",
        provider_message_id: "console-sms-1",
        error_message: "",
        sent_at: "2026-12-21T09:00:00Z",
        created_at: "2026-12-21T09:00:00Z",
      },
    ]);

    renderAppAt("/profile");

    expect(await screen.findByText(/Recent Notifications/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/Your General Consultation is confirmed/i)
    ).toBeInTheDocument();
  });

  it("displays and filters notification logs in AdminDashboardPage", async () => {
    const admin = {
      id: "a-1",
      email: "admin@smartqueue.local",
      full_name: "Org Admin",
      phone_number: "+15550100000",
      role: "ADMIN" as const,
      timezone: "America/New_York",
      email_notifications_enabled: true,
      sms_notifications_enabled: true,
      created_at: "2026-12-21T00:00:00Z",
    };
    authStorage.setSession("acc", "ref", admin);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(admin);
    vi.spyOn(adminApi.adminLocationsApi, "list").mockResolvedValue([]);
    vi.spyOn(adminApi.adminServicesApi, "list").mockResolvedValue([]);
    vi.spyOn(adminApi.adminProvidersApi, "list").mockResolvedValue([]);
    const adminNotifSpy = vi
      .spyOn(notificationsApi, "fetchAdminNotifications")
      .mockResolvedValue([
        {
          id: "n-2",
          channel: "EMAIL",
          event_type: "REMINDER_24H",
          recipient_address: "jane@example.com",
          subject: "Reminder: Tomorrow's Appointment",
          body: "Reminder body",
          status: "SENT",
          provider_message_id: "ses-1",
          error_message: "",
          sent_at: "2026-12-21T09:00:00Z",
          created_at: "2026-12-21T09:00:00Z",
        },
      ]);

    renderAppAt("/admin");

    fireEvent.click(
      await screen.findByRole("button", { name: /^Notifications$/i })
    );
    expect(await screen.findByText(/REMINDER_24H/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Filter Channel/i), {
      target: { value: "SMS" },
    });

    await waitFor(() => {
      expect(adminNotifSpy).toHaveBeenCalledWith({
        channel: "SMS",
        status: "",
      });
    });
  });
});
