import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";

import { authStorage } from "./authStorage";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

let onAuthFailure: (() => void) | null = null;
let refreshPromise: Promise<string | null> | null = null;

export function registerAuthFailureHandler(handler: () => void): void {
  onAuthFailure = handler;
}

interface RetriableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

const AUTH_BYPASS_PATHS = ["/auth/token/", "/auth/token/refresh/", "/auth/register/"];

apiClient.interceptors.request.use((config) => {
  const token = authStorage.getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

async function refreshAccessToken(): Promise<string | null> {
  const refresh = authStorage.getRefreshToken();
  if (!refresh) return null;

  try {
    const { data } = await axios.post<{ access: string; refresh?: string }>(
      `${API_BASE_URL}/auth/token/refresh/`,
      { refresh }
    );
    authStorage.setTokens(data.access, data.refresh);
    return data.access;
  } catch {
    authStorage.clear();
    onAuthFailure?.();
    return null;
  }
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetriableConfig | undefined;
    const url = originalRequest?.url ?? "";
    const isAuthBypass = AUTH_BYPASS_PATHS.some((path) => url.includes(path));

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthBypass
    ) {
      originalRequest._retry = true;
      if (!refreshPromise) {
        refreshPromise = refreshAccessToken().finally(() => {
          refreshPromise = null;
        });
      }
      const nextToken = await refreshPromise;
      if (nextToken) {
        originalRequest.headers.Authorization = `Bearer ${nextToken}`;
        return apiClient(originalRequest);
      }
    }

    return Promise.reject(error);
  }
);

export function extractApiErrorMessage(err: unknown): string {
  if (!axios.isAxiosError(err)) {
    return "An unexpected error occurred.";
  }
  const data = err.response?.data;
  if (!data || typeof data !== "object") {
    return err.message || "Request failed.";
  }
  if ("detail" in data && typeof data.detail === "string") {
    return data.detail;
  }
  const firstEntry = Object.entries(data as Record<string, unknown>)[0];
  if (firstEntry) {
    const [field, value] = firstEntry;
    if (Array.isArray(value) && typeof value[0] === "string") {
      return `${field}: ${value[0]}`;
    }
    if (typeof value === "string") {
      return `${field}: ${value}`;
    }
  }
  return "Request validation failed.";
}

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
