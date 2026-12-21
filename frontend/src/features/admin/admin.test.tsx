import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as adminApi from "./api";

function renderAdmin() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("AdminDashboardPage", () => {
  const adminUser = {
    id: "admin-1",
    email: "admin@smartqueue.local",
    full_name: "Org Admin",
    phone_number: "+15550100001",
    role: "ADMIN" as const,
    timezone: "America/New_York",
    email_notifications_enabled: true,
    sms_notifications_enabled: true,
    created_at: "2026-12-21T00:00:00Z",
  };

  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    authStorage.setSession("jwt-admin-token", "ref", adminUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(adminUser);
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
    vi.spyOn(adminApi.adminLocationsApi, "list").mockResolvedValue([
      {
        id: "loc-1",
        name: "Downtown Clinic",
        slug: "downtown",
        address: "100 Main St",
        phone_number: "+15550001111",
        timezone: "America/New_York",
        checkin_window_minutes: 30,
        max_walkin_queue_size: 50,
        is_active: true,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      },
    ]);
    vi.spyOn(adminApi.adminServicesApi, "list").mockResolvedValue([]);
    vi.spyOn(adminApi.adminProvidersApi, "list").mockResolvedValue([]);

    vi.spyOn(adminApi.adminAnalyticsApi, "overview").mockResolvedValue({
      start_date: "2026-12-08",
      end_date: "2026-12-21",
      location: "all",
      total_appointments: 42,
      confirmed_appointments: 10,
      completed_appointments: 28,
      cancelled_appointments: 2,
      no_show_appointments: 2,
      cancellation_rate_percent: 4.8,
      no_show_rate_percent: 4.8,
      utilization_percent: 68.5,
      total_queue_entries: 50,
      walkin_queue_entries: 22,
      scheduled_queue_entries: 28,
      avg_wait_minutes: 11.4,
      avg_service_minutes: 18.2,
    });
    vi.spyOn(adminApi.adminAnalyticsApi, "trends").mockResolvedValue({
      start_date: "2026-12-08",
      end_date: "2026-12-21",
      location: "all",
      series: [
        {
          date: "2026-12-20",
          bookings: 8,
          completed: 6,
          cancelled: 1,
          no_show: 1,
          walkins: 4,
        },
        {
          date: "2026-12-21",
          bookings: 10,
          completed: 8,
          cancelled: 0,
          no_show: 0,
          walkins: 5,
        },
      ],
    });
    vi.spyOn(adminApi.adminAnalyticsApi, "peakHours").mockResolvedValue({
      start_date: "2026-12-08",
      end_date: "2026-12-21",
      location: "all",
      hours: Array.from({ length: 24 }, (_, hour) => ({
        hour,
        label: `${String(hour).padStart(2, "0")}:00`,
        appointments: hour === 10 ? 12 : 1,
        walkins: hour === 10 ? 4 : 0,
        total: hour === 10 ? 16 : 1,
      })),
    });
    vi.spyOn(adminApi.adminAnalyticsApi, "breakdown").mockResolvedValue({
      start_date: "2026-12-08",
      end_date: "2026-12-21",
      location: "all",
      by_service: [
        {
          service_id: "svc-1",
          service_name: "General Consultation",
          location_name: "Downtown Clinic",
          bookings: 25,
          completed: 20,
          estimated_revenue: "1000.00",
        },
      ],
      by_provider: [
        {
          provider_id: "prov-1",
          provider_name: "Dr. Patel",
          location_name: "Downtown Clinic",
          total_bookings: 25,
          completed_bookings: 20,
          no_show_bookings: 1,
          avg_service_minutes: 18.2,
        },
      ],
    });
  });

  it("blocks non-admin roles from accessing /admin", async () => {
    const staffUser = { ...adminUser, role: "STAFF" as const };
    authStorage.setSession("jwt-staff", "ref", staffUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(staffUser);

    renderAdmin();

    await waitFor(() => {
      expect(
        screen.queryByRole("heading", { name: /Organization Admin Setup/i })
      ).not.toBeInTheDocument();
    });
  });

  it("renders analytics KPIs, breakdowns, filters, and supports CSV export", async () => {
    const exportSpy = vi
      .spyOn(adminApi.adminAnalyticsApi, "exportCsv")
      .mockResolvedValue({
        blob: new Blob(["metric,value\n"], { type: "text/csv" }),
        filename: "analytics_all_2026-12-08_2026-12-21.csv",
      });

    renderAdmin();

    expect(
      await screen.findByRole("heading", { name: /Organization Admin Setup/i })
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Analytics/i }));

    expect(await screen.findByText("42")).toBeInTheDocument();
    expect(screen.getByText("68.5%")).toBeInTheDocument();
    expect(screen.getByText("11.4 min")).toBeInTheDocument();
    expect(screen.getByText("General Consultation")).toBeInTheDocument();
    expect(screen.getByText("Dr. Patel")).toBeInTheDocument();
    expect(screen.getByText("$1000.00")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Branch Scope"), {
      target: { value: "downtown" },
    });

    await waitFor(() => {
      expect(adminApi.adminAnalyticsApi.overview).toHaveBeenCalledWith(
        expect.objectContaining({ location: "downtown" })
      );
    });

    fireEvent.click(screen.getByRole("button", { name: /Export & Archive/i }));

    await waitFor(() => {
      expect(exportSpy).toHaveBeenCalledWith(
        expect.objectContaining({ location: "downtown", archive: true })
      );
    });
    expect(
      await screen.findByText(/archived copy to storage/i)
    ).toBeInTheDocument();
  });

  it("switches to Audit Logs tab and filters audit trail entries", async () => {
    const auditSpy = vi
      .spyOn(adminApi.adminAuditLogsApi, "list")
      .mockResolvedValue([
        {
          id: "audit-1",
          actor: "admin-1",
          actor_email: "admin@smartqueue.local",
          action: "APPOINTMENT_CANCELLED",
          entity_type: "Appointment",
          entity_id: "appt-123",
          metadata: { reference_code: "APT-ABC123", reason: "Schedule conflict" },
          created_at: "2026-12-21T09:00:00Z",
        },
      ]);

    renderAdmin();

    await screen.findByRole("heading", { name: /Organization Admin Setup/i });
    fireEvent.click(screen.getByRole("button", { name: /Audit Logs/i }));

    expect(
      await screen.findByText("Platform Audit Trail")
    ).toBeInTheDocument();
    expect(await screen.findByText("APT-ABC123", { exact: false })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Filter Audit Action"), {
      target: { value: "ANALYTICS_EXPORTED" },
    });

    await waitFor(() => {
      expect(auditSpy).toHaveBeenCalledWith({
        action: "ANALYTICS_EXPORTED",
        entity_type: undefined,
      });
    });
  });
});
