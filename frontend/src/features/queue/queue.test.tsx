import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import type { QueueEntryRecord } from "../../shared/api/types";
import * as authApi from "../auth/api";
import { AuthProvider } from "../auth/AuthContext";
import * as locationsApi from "../locations/api";
import * as queueApi from "./api";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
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
    MockWebSocket.instances.push(this);
  }
}

function renderQueueAt(path: string) {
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

describe("Live Queue Check-In & Ticket Tracker", () => {
  const sampleTicket: QueueEntryRecord = {
    id: "ticket-1",
    location: "loc-1",
    location_name: "Downtown Clinic",
    location_slug: "downtown",
    service: "svc-1",
    service_name: "General Consultation",
    provider: null,
    provider_name: null,
    appointment: null,
    customer_name: "Jane Customer",
    queue_date: "2026-12-21",
    token_number: "A-004",
    priority_score: 0,
    status: "WAITING",
    counter_label: "",
    recall_count: 0,
    position: 3,
    estimated_wait_minutes: 18,
    joined_at: "2026-12-21T09:00:00Z",
    called_at: null,
    service_started_at: null,
    completed_at: null,
  };

  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
    authStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("updates live ticket position and shows counter callout over WebSocket", async () => {
    vi.spyOn(queueApi, "fetchQueueTicket").mockResolvedValue(sampleTicket);

    renderQueueAt("/queue/ticket/ticket-1");

    expect(await screen.findByText("A-004")).toBeInTheDocument();
    expect(screen.getByText("#3")).toBeInTheDocument();
    expect(screen.getByText("~18 min")).toBeInTheDocument();

    const ws = MockWebSocket.instances[0];
    expect(ws.url).toContain("/ws/queue/ticket/ticket-1/");

    act(() => {
      ws.onopen?.();
      ws.onmessage?.(
        new MessageEvent("message", {
          data: JSON.stringify({
            type: "ticket.update",
            payload: {
              ...sampleTicket,
              status: "CALLED",
              counter_label: "Counter 3",
              position: 0,
              estimated_wait_minutes: 0,
            },
          }),
        })
      );
    });

    expect(await screen.findByText(/It's your turn!/i)).toBeInTheDocument();
    expect(screen.getByText("Counter 3")).toBeInTheDocument();
  });

  it("checks in appointment by reference code and opens live ticket", async () => {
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
    vi.spyOn(locationsApi, "fetchLocations").mockResolvedValue([]);
    vi.spyOn(locationsApi, "fetchLocationServices").mockResolvedValue([]);
    const checkInSpy = vi
      .spyOn(queueApi, "checkInAppointment")
      .mockResolvedValue(sampleTicket);
    vi.spyOn(queueApi, "fetchQueueTicket").mockResolvedValue(sampleTicket);

    renderQueueAt("/queue");

    fireEvent.change(await screen.findByLabelText(/Reference Code/i), {
      target: { value: "apt-9f4k2m" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: /Check In & Track Queue/i })
    );

    await waitFor(() => {
      expect(checkInSpy).toHaveBeenCalledWith("APT-9F4K2M");
    });
    expect(await screen.findByText("A-004")).toBeInTheDocument();
  });
});
