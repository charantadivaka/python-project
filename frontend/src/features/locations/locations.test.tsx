import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import * as adminApi from "../admin/api";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import * as locationsApi from "./api";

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

describe("Branch Directory & Admin Catalog Views", () => {
  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("renders branch list and navigates to branch services/providers", async () => {
    const branch = {
      id: "loc-1",
      name: "Downtown Clinic",
      slug: "downtown",
      address: "120 Main St",
      phone_number: "+15550101000",
      timezone: "America/New_York",
      checkin_window_minutes: 30,
      max_walkin_queue_size: 50,
      is_active: true,
      created_at: "2026-12-21T00:00:00Z",
      updated_at: "2026-12-21T00:00:00Z",
    };

    vi.spyOn(locationsApi, "fetchLocations").mockResolvedValue([branch]);
    vi.spyOn(locationsApi, "fetchLocationBySlug").mockResolvedValue(branch);
    vi.spyOn(locationsApi, "fetchLocationServices").mockResolvedValue([
      {
        id: "svc-1",
        location: "loc-1",
        location_name: "Downtown Clinic",
        name: "General Consultation",
        description: "30-minute consultation",
        duration_minutes: 30,
        buffer_before_minutes: 0,
        buffer_after_minutes: 5,
        total_slot_minutes: 35,
        queue_prefix: "A",
        price: "50.00",
        is_walkin_enabled: true,
        is_active: true,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      },
    ]);
    const provSpy = vi
      .spyOn(locationsApi, "fetchLocationProviders")
      .mockResolvedValue([
        {
          id: "prov-1",
          display_name: "Dr. Maya Lin",
          bio: "Primary specialist",
          avatar: null,
          location: "loc-1",
          location_name: "Downtown Clinic",
          services: ["svc-1"],
          is_accepting_walkins: true,
          current_status: "AVAILABLE",
        },
      ]);

    renderAppAt("/locations");
    expect(await screen.findByText("Downtown Clinic")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("link", { name: /View Services & Providers/i })
    );

    expect(await screen.findByText("General Consultation")).toBeInTheDocument();
    expect(await screen.findByText("Dr. Maya Lin")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Filter Providers/i }));
    await waitFor(() => {
      expect(provSpy).toHaveBeenCalledWith("downtown", "svc-1");
    });
  });

  it("allows ADMIN user to create a branch from AdminDashboardPage", async () => {
    const adminUser = {
      id: "admin-1",
      email: "admin@smartqueue.local",
      full_name: "Org Admin",
      phone_number: "+15550100000",
      role: "ADMIN" as const,
      timezone: "America/New_York",
      email_notifications_enabled: true,
      sms_notifications_enabled: true,
      created_at: "2026-12-21T00:00:00Z",
    };
    authStorage.setSession("acc", "ref", adminUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(adminUser);
    vi.spyOn(adminApi.adminLocationsApi, "list").mockResolvedValue([]);
    vi.spyOn(adminApi.adminServicesApi, "list").mockResolvedValue([]);
    vi.spyOn(adminApi.adminProvidersApi, "list").mockResolvedValue([]);
    const createSpy = vi
      .spyOn(adminApi.adminLocationsApi, "create")
      .mockResolvedValue({
        id: "loc-new",
        name: "Westside Clinic",
        slug: "westside",
        address: "99 Elm St",
        phone_number: "",
        timezone: "America/New_York",
        checkin_window_minutes: 30,
        max_walkin_queue_size: 50,
        is_active: true,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      });

    renderAppAt("/admin");

    expect(
      await screen.findByRole("heading", { name: /Organization Admin Setup/i })
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Branch Name/i), {
      target: { value: "Westside Clinic" },
    });
    fireEvent.change(screen.getByLabelText(/URL Slug/i), {
      target: { value: "westside" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Branch/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Westside Clinic",
          slug: "westside",
        })
      );
    });
  });
});
