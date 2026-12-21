import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as locationsApi from "../locations/api";
import * as bookingApi from "./api";

function renderBookingAt(path: string) {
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

describe("Booking Wizard", () => {
  const customerUser = {
    id: "cust-1",
    email: "cust@example.com",
    full_name: "Jane Customer",
    phone_number: "+15551234567",
    role: "CUSTOMER" as const,
    timezone: "America/New_York",
    email_notifications_enabled: true,
    sms_notifications_enabled: true,
    created_at: "2026-12-21T00:00:00Z",
  };

  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    authStorage.setSession("acc", "ref", customerUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(customerUser);
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
    vi.spyOn(locationsApi, "fetchLocations").mockResolvedValue([
      {
        id: "loc-1",
        name: "Downtown Clinic",
        slug: "downtown",
        address: "120 Main St",
        phone_number: "",
        timezone: "America/New_York",
        checkin_window_minutes: 30,
        max_walkin_queue_size: 50,
        is_active: true,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      },
    ]);
    vi.spyOn(locationsApi, "fetchLocationServices").mockResolvedValue([
      {
        id: "svc-1",
        location: "loc-1",
        location_name: "Downtown Clinic",
        name: "General Consultation",
        description: "",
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
    vi.spyOn(locationsApi, "fetchLocationProviders").mockResolvedValue([
      {
        id: "prov-1",
        display_name: "Dr. Maya Lin",
        bio: "",
        avatar: null,
        location: "loc-1",
        location_name: "Downtown Clinic",
        services: ["svc-1"],
        is_accepting_walkins: true,
        current_status: "AVAILABLE",
      },
    ]);
  });

  it("holds a slot with countdown and confirms appointment", async () => {
    vi.spyOn(bookingApi, "fetchAvailableSlots").mockResolvedValue({
      location: "downtown",
      timezone: "America/New_York",
      service: "svc-1",
      date: "2026-12-22",
      slots: [
        {
          provider_id: "prov-1",
          provider_name: "Dr. Maya Lin",
          start_at: "2026-12-22T14:00:00Z",
          end_at: "2026-12-22T14:30:00Z",
          local_start: "09:00",
          local_end: "09:30",
        },
      ],
    });

    const holdSpy = vi
      .spyOn(bookingApi, "acquireSlotHold")
      .mockResolvedValue({
        hold_token: "hold-xyz",
        provider: "prov-1",
        start_at: "2026-12-22T14:00:00Z",
        end_at: "2026-12-22T14:30:00Z",
        expires_at: new Date(Date.now() + 295_000).toISOString(),
      });

    const createSpy = vi
      .spyOn(bookingApi, "createAppointment")
      .mockResolvedValue({
        id: "appt-1",
        reference_code: "APT-9F4K2M",
        status: "CONFIRMED",
        location: "loc-1",
        location_name: "Downtown Clinic",
        location_slug: "downtown",
        location_timezone: "America/New_York",
        service: "svc-1",
        service_name: "General Consultation",
        duration_minutes: 30,
        provider: "prov-1",
        provider_name: "Dr. Maya Lin",
        customer: "cust-1",
        customer_name: "Jane Customer",
        customer_email: "cust@example.com",
        start_at: "2026-12-22T14:00:00Z",
        end_at: "2026-12-22T14:30:00Z",
        notes: "First visit",
        rescheduled_from: null,
        cancellation_reason: "",
        cancelled_at: null,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      });

    renderBookingAt("/book?location=downtown&service=svc-1");

    const slotBtn = await screen.findByRole("button", { name: /09:00 – 09:30/i });
    fireEvent.click(slotBtn);

    await waitFor(() => {
      expect(holdSpy).toHaveBeenCalledWith({
        provider: "prov-1",
        service: "svc-1",
        start_at: "2026-12-22T14:00:00Z",
      });
    });

    expect(
      await screen.findByText(/Slot reserved while you confirm/i)
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Notes/i), {
      target: { value: "First visit" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: /Confirm Appointment/i })
    );

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith({
        provider: "prov-1",
        service: "svc-1",
        start_at: "2026-12-22T14:00:00Z",
        notes: "First visit",
        hold_token: "hold-xyz",
      });
    });

    expect(await screen.findByText("APT-9F4K2M")).toBeInTheDocument();
  });

  it("displays conflict banner and refreshes slots on 409 hold conflict", async () => {
    const slotsSpy = vi
      .spyOn(bookingApi, "fetchAvailableSlots")
      .mockResolvedValue({
        location: "downtown",
        timezone: "America/New_York",
        service: "svc-1",
        date: "2026-12-22",
        slots: [
          {
            provider_id: "prov-1",
            provider_name: "Dr. Maya Lin",
            start_at: "2026-12-22T14:00:00Z",
            end_at: "2026-12-22T14:30:00Z",
            local_start: "09:00",
            local_end: "09:30",
          },
        ],
      });

    const conflictErr = new AxiosError(
      "Conflict",
      "409",
      undefined,
      undefined,
      {
        status: 409,
        statusText: "Conflict",
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: "This slot is currently being reserved by another customer." },
      }
    );
    vi.spyOn(bookingApi, "acquireSlotHold").mockRejectedValue(conflictErr);

    renderBookingAt("/book?location=downtown&service=svc-1");
    const slotBtn = await screen.findByRole("button", { name: /09:00 – 09:30/i });
    fireEvent.click(slotBtn);

    expect(
      await screen.findByText(/currently being reserved by another customer/i)
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(slotsSpy.mock.calls.length).toBeGreaterThanOrEqual(2);
    });
  });
});
