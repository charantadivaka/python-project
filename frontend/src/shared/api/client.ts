import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

export interface HealthCheckResponse {
  status: "ok" | "degraded";
  environment: string;
  checks: {
    database: "ok" | "error";
    redis: "ok" | "error";
  };
}

export async function fetchHealthStatus(): Promise<HealthCheckResponse> {
  const { data } = await apiClient.get<HealthCheckResponse>("/health/");
  return data;
}
