import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { AppProviders } from "./providers";
import * as apiClient from "../shared/api/client";

describe("App shell", () => {
  it("renders platform heading and online health status", async () => {
    vi.spyOn(apiClient, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      environment: "local",
      checks: { database: "ok", redis: "ok" },
    });

    render(
      <AppProviders>
        <App />
      </AppProviders>
    );

    expect(
      screen.getByText(/Smart Appointment & Queue Management/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/API Online \(DB: ok, Redis: ok\)/i)
    ).toBeInTheDocument();
  });
});
