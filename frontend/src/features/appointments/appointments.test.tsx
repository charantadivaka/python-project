import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import type { AppointmentRecord } from "../../shared/api/types";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as bookingApi from "../booking/api";
import * as appointmentsApi from "./api";

function renderAppointmentsPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/my-appointments"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("My Appointments Portal", () => {
  const sampleAppt: AppointmentRecord = {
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
    start_at: "2026-12-24T14:00:00Z",
    end_at: "2026-12-24T14:30:00Z",
    notes: "Bring lab report",
    rescheduled_from: null,
    cancellation_reason: "",
    cancelled_at: null,
    created_at: "2026-12-21T00:00:00Z",
    updated_at: "2026-12-21T00:00:00Z",
  };

  beforeEach(() => {
    authStorage.clear();
    vi.restoreAllMocks();
    const user = {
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
    authStorage.setSession("acc", "ref", user);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(user);
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("cancels an upcoming appointment via CancelModal", async () => {
    vi.spyOn(appointmentsApi, "fetchMyAppointments").mockResolvedValue([
      sampleAppt,
    ]);
    const cancelSpy = vi
      .spyOn(appointmentsApi, "cancelAppointment")
      .mockResolvedValue({ ...sampleAppt, status: "CANCELLED" });

    renderAppointmentsPage();

    expect(await screen.findByText("APT-9F4K2M")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Cancel$/i }));

    fireEvent.change(screen.getByLabelText(/Reason/i), {
      target: { value: "Travel conflict" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: /Confirm Cancellation/i })
    );

    await waitFor(() => {
      expect(cancelSpy).toHaveBeenCalledWith("appt-1", "Travel conflict");
    });
    expect(
      await screen.findByText(/Appointment cancelled and slot released/i)
    ).toBeInTheDocument();
  });

  it("reschedules an upcoming appointment via RescheduleModal", async () => {
    vi.spyOn(appointmentsApi, "fetchMyAppointments").mockResolvedValue([
      sampleAppt,
    ]);
    vi.spyOn(bookingApi, "fetchAvailableSlots").mockResolvedValue({
      location: "downtown",
      timezone: "America/New_York",
      service: "svc-1",
      date: "2026-12-25",
      slots: [
        {
          provider_id: "prov-1",
          provider_name: "Dr. Maya Lin",
          start_at: "2026-12-25T15:00:00Z",
          end_at: "2026-12-25T15:30:00Z",
          local_start: "10:00",
          local_end: "10:30",
        },
      ],
    });
    vi.spyOn(bookingApi, "acquireSlotHold").mockResolvedValue({
      hold_token: "hold-resched",
      provider: "prov-1",
      start_at: "2026-12-25T15:00:00Z",
      end_at: "2026-12-25T15:30:00Z",
      expires_at: new Date(Date.now() + 295_000).toISOString(),
    });
    const reschedSpy = vi
      .spyOn(appointmentsApi, "rescheduleAppointment")
      .mockResolvedValue({
        ...sampleAppt,
        id: "appt-2",
        reference_code: "APT-NEW123",
        rescheduled_from: "appt-1",
      });

    renderAppointmentsPage();

    expect(await screen.findByText("APT-9F4K2M")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Reschedule$/i }));

    const slotBtn = await screen.findByRole("button", { name: /10:00 – 10:30/i });
    fireEvent.click(slotBtn);

    const confirmBtn = await screen.findByRole("button", {
      name: /Confirm Reschedule/i,
    });
    await waitFor(() => expect(confirmBtn).toBeEnabled());
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(reschedSpy).toHaveBeenCalledWith("appt-1", {
        start_at: "2026-12-25T15:00:00Z",
        provider: "prov-1",
        hold_token: "hold-resched",
      });
    });
    expect(
      await screen.findByText(/Appointment rescheduled \(APT-NEW123\)/i)
    ).toBeInTheDocument();
  });
});
