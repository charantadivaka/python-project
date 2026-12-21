import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "../../app/router";
import { authStorage } from "../../shared/api/authStorage";
import * as apiClient from "../../shared/api/client";
import type { QueueBoardSnapshot } from "../../shared/api/types";
import { AuthProvider } from "../auth/AuthContext";
import * as queueApi from "./api";

class MockBoardWebSocket {
  static instances: MockBoardWebSocket[] = [];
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
    MockBoardWebSocket.instances.push(this);
  }
}

function renderDisplay(path: string) {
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

describe("LobbyDisplayPage", () => {
  const initialBoard: QueueBoardSnapshot = {
    location: "downtown",
    location_name: "Downtown Clinic",
    timezone: "America/New_York",
    queue_date: "2026-12-21",
    active_counters: 2,
    now_serving: [],
    waiting: [
      {
        id: "t-1",
        location: "loc-1",
        location_name: "Downtown Clinic",
        location_slug: "downtown",
        service: "svc-1",
        service_name: "General Consultation",
        provider: null,
        provider_name: null,
        appointment: null,
        customer_name: "Alice",
        queue_date: "2026-12-21",
        token_number: "A-001",
        priority_score: 100,
        status: "WAITING",
        counter_label: "",
        recall_count: 0,
        position: 1,
        estimated_wait_minutes: 5,
        joined_at: "2026-12-21T09:00:00Z",
        called_at: null,
        service_started_at: null,
        completed_at: null,
      },
    ],
    skipped: [],
  };

  beforeEach(() => {
    MockBoardWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockBoardWebSocket);
    authStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });
  });

  it("renders waiting queue and updates Now Serving over WebSocket", async () => {
    vi.spyOn(queueApi, "fetchQueueBoard").mockResolvedValue(initialBoard);

    renderDisplay("/display/downtown");

    expect(
      await screen.findByText(/Downtown Clinic — Queue Board/i)
    ).toBeInTheDocument();
    expect(screen.getByText("A-001")).toBeInTheDocument();
    expect(screen.getByText("Scheduled Check-In")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Chime Muted/i }));
    expect(screen.getByRole("button", { name: /Chime On/i })).toBeInTheDocument();

    const ws = MockBoardWebSocket.instances[0];
    expect(ws.url).toContain("/ws/queue/downtown/");

    act(() => {
      ws.onopen?.();
      ws.onmessage?.(
        new MessageEvent("message", {
          data: JSON.stringify({
            type: "board.update",
            payload: {
              ...initialBoard,
              now_serving: [
                {
                  ...initialBoard.waiting[0],
                  status: "CALLED",
                  counter_label: "Room 4",
                },
              ],
              waiting: [],
            },
          }),
        })
      );
    });

    expect(await screen.findByText("Room 4")).toBeInTheDocument();
    expect(screen.getByText("CALLED")).toBeInTheDocument();
  });
});
