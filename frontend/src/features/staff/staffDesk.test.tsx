import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import type { QueueBoardSnapshot } from "../../shared/api/types";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as locationsApi from "../locations/api";
import * as queueApi from "../queue/api";
import * as staffApi from "./api";

class MockStaffWebSocket {
  static instances: MockStaffWebSocket[] = [];
  static OPEN = 1;
  readyState = 1;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  url: string;
  send = vi.fn();
  close = vi.fn();

  constructor(url: string) {
    this.url = url;
    MockStaffWebSocket.instances.push(this);
  }
}

function renderStaffDesk() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/staff"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("StaffDeskPage", () => {
  const staffUser = {
    id: "staff-1",
    email: "staff@smartqueue.local",
    full_name: "Front Desk Staff",
    phone_number: "+15550100002",
    role: "STAFF" as const,
    timezone: "America/New_York",
    email_notifications_enabled: true,
    sms_notifications_enabled: true,
    created_at: "2026-12-21T00:00:00Z",
  };

  const sampleBoard: QueueBoardSnapshot = {
    location: "downtown",
    location_name: "Downtown Clinic",
    timezone: "America/New_York",
    queue_date: "2026-12-21",
    active_counters: 1,
    now_serving: [
      {
        id: "q-called",
        location: "loc-1",
        location_name: "Downtown Clinic",
        location_slug: "downtown",
        service: "svc-1",
        service_name: "General Consultation",
        provider: null,
        provider_name: null,
        appointment: null,
        customer_name: "Bob Walkin",
        queue_date: "2026-12-21",
        token_number: "A-001",
        priority_score: 0,
        status: "CALLED",
        counter_label: "Counter 1",
        recall_count: 1,
        position: 0,
        estimated_wait_minutes: 0,
        joined_at: "2026-12-21T09:00:00Z",
        called_at: "2026-12-21T09:05:00Z",
        service_started_at: null,
        completed_at: null,
      },
    ],
    waiting: [],
    skipped: [],
  };

  beforeEach(() => {
    MockStaffWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockStaffWebSocket);
    authStorage.clear();
    vi.restoreAllMocks();
    authStorage.setSession("jwt-staff-token", "ref", staffUser);
    vi.spyOn(authApi, "fetchMe").mockResolvedValue(staffUser);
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
        address: "",
        phone_number: "",
        timezone: "America/New_York",
        checkin_window_minutes: 30,
        max_walkin_queue_size: 50,
        is_active: true,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      },
    ]);
    vi.spyOn(locationsApi, "fetchLocationServices").mockResolvedValue([]);
    vi.spyOn(staffApi, "fetchStaffQueueBoard").mockResolvedValue(sampleBoard);
  });

  it("connects staff WebSocket with JWT and executes Check-In, Call Next, and Start", async () => {
    vi.spyOn(staffApi, "fetchStaffTodayAppointments").mockResolvedValue([
      {
        id: "appt-1",
        reference_code: "APT-DESK1",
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
        customer_name: "Alice Scheduled",
        customer_email: "alice@example.com",
        start_at: "2026-12-21T14:00:00Z",
        end_at: "2026-12-21T14:30:00Z",
        notes: "",
        rescheduled_from: null,
        cancellation_reason: "",
        cancelled_at: null,
        created_at: "2026-12-21T00:00:00Z",
        updated_at: "2026-12-21T00:00:00Z",
      },
    ]);
    const checkInSpy = vi
      .spyOn(queueApi, "checkInAppointment")
      .mockResolvedValue({
        ...sampleBoard.now_serving[0],
        id: "q-2",
        token_number: "A-002",
        status: "WAITING",
      });
    const callNextSpy = vi
      .spyOn(staffApi, "callNextTicket")
      .mockResolvedValue(sampleBoard.now_serving[0]);
    const actionSpy = vi
      .spyOn(staffApi, "performQueueAction")
      .mockResolvedValue({
        ...sampleBoard.now_serving[0],
        status: "IN_SERVICE",
      });

    renderStaffDesk();

    expect(await screen.findByText("Alice Scheduled")).toBeInTheDocument();
    expect(await screen.findByText("A-001")).toBeInTheDocument();

    expect(MockStaffWebSocket.instances[0]?.url).toContain(
      "/ws/staff/downtown/?token=jwt-staff-token"
    );

    fireEvent.click(screen.getByRole("button", { name: /Check In/i }));
    await waitFor(() => {
      expect(checkInSpy).toHaveBeenCalledWith("APT-DESK1");
    });

    fireEvent.click(screen.getByRole("button", { name: /Call Next/i }));
    await waitFor(() => {
      expect(callNextSpy).toHaveBeenCalledWith("downtown", {
        counter_label: "Counter 1",
      });
    });

    fireEvent.click(screen.getByRole("button", { name: /^Start$/i }));
    await waitFor(() => {
      expect(actionSpy).toHaveBeenCalledWith("q-called", "start", "Counter 1");
    });
  });
});
