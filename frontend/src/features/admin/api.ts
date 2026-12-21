import { apiClient } from "../../shared/api/client";
import type {
  AnalyticsBreakdownResponse,
  AnalyticsOverview,
  AnalyticsPeakHoursResponse,
  AnalyticsTrendsResponse,
  AuditLogRecord,
  AvailabilityRule,
  BranchLocation,
  BranchService,
  PaginatedResponse,
  ProviderProfile,
  TimeOffBlock,
} from "../../shared/api/types";

export interface CreateLocationPayload {
  name: string;
  slug: string;
  address?: string;
  phone_number?: string;
  timezone: string;
  checkin_window_minutes?: number;
  max_walkin_queue_size?: number;
  is_active?: boolean;
}

export interface CreateServicePayload {
  location: string;
  name: string;
  description?: string;
  duration_minutes: number;
  buffer_before_minutes?: number;
  buffer_after_minutes?: number;
  queue_prefix: string;
  price: string;
  is_walkin_enabled?: boolean;
  is_active?: boolean;
}

export interface CreateAvailabilityRulePayload {
  provider: string;
  day_of_week: number;
  start_time: string;
  end_time: string;
  is_active?: boolean;
}

export interface CreateTimeOffPayload {
  provider: string;
  start_at: string;
  end_at: string;
  reason?: string;
}

export const adminLocationsApi = {
  async list(): Promise<BranchLocation[]> {
    const { data } = await apiClient.get<PaginatedResponse<BranchLocation>>(
      "/admin/locations/"
    );
    return data.results;
  },
  async create(payload: CreateLocationPayload): Promise<BranchLocation> {
    const { data } = await apiClient.post<BranchLocation>(
      "/admin/locations/",
      payload
    );
    return data;
  },
  async remove(id: string): Promise<void> {
    await apiClient.delete(`/admin/locations/${id}/`);
  },
};

export const adminServicesApi = {
  async list(locationId?: string): Promise<BranchService[]> {
    const { data } = await apiClient.get<PaginatedResponse<BranchService>>(
      "/admin/services/",
      { params: locationId ? { location: locationId } : undefined }
    );
    return data.results;
  },
  async create(payload: CreateServicePayload): Promise<BranchService> {
    const { data } = await apiClient.post<BranchService>(
      "/admin/services/",
      payload
    );
    return data;
  },
  async remove(id: string): Promise<void> {
    await apiClient.delete(`/admin/services/${id}/`);
  },
};

export const adminProvidersApi = {
  async list(locationId?: string): Promise<ProviderProfile[]> {
    const { data } = await apiClient.get<PaginatedResponse<ProviderProfile>>(
      "/admin/providers/",
      { params: locationId ? { location: locationId } : undefined }
    );
    return data.results;
  },
};

export const availabilityRulesApi = {
  async list(providerId?: string): Promise<AvailabilityRule[]> {
    const { data } = await apiClient.get<PaginatedResponse<AvailabilityRule>>(
      "/scheduling/availability-rules/",
      { params: providerId ? { provider: providerId } : undefined }
    );
    return data.results;
  },
  async create(payload: CreateAvailabilityRulePayload): Promise<AvailabilityRule> {
    const { data } = await apiClient.post<AvailabilityRule>(
      "/scheduling/availability-rules/",
      payload
    );
    return data;
  },
  async remove(id: string): Promise<void> {
    await apiClient.delete(`/scheduling/availability-rules/${id}/`);
  },
};

export const timeOffApi = {
  async list(providerId?: string): Promise<TimeOffBlock[]> {
    const { data } = await apiClient.get<PaginatedResponse<TimeOffBlock>>(
      "/scheduling/time-off/",
      { params: providerId ? { provider: providerId } : undefined }
    );
    return data.results;
  },
  async create(payload: CreateTimeOffPayload): Promise<TimeOffBlock> {
    const { data } = await apiClient.post<TimeOffBlock>(
      "/scheduling/time-off/",
      payload
    );
    return data;
  },
  async remove(id: string): Promise<void> {
    await apiClient.delete(`/scheduling/time-off/${id}/`);
  },
};

export interface AnalyticsFilterParams {
  start_date?: string;
  end_date?: string;
  location?: string;
}

function buildAnalyticsParams(
  filters?: AnalyticsFilterParams
): Record<string, string> {
  const params: Record<string, string> = {};
  if (filters?.start_date) params.start_date = filters.start_date;
  if (filters?.end_date) params.end_date = filters.end_date;
  if (filters?.location) params.location = filters.location;
  return params;
}

export const adminAnalyticsApi = {
  async overview(filters?: AnalyticsFilterParams): Promise<AnalyticsOverview> {
    const { data } = await apiClient.get<AnalyticsOverview>(
      "/admin/analytics/overview/",
      { params: buildAnalyticsParams(filters) }
    );
    return data;
  },
  async trends(
    filters?: AnalyticsFilterParams
  ): Promise<AnalyticsTrendsResponse> {
    const { data } = await apiClient.get<AnalyticsTrendsResponse>(
      "/admin/analytics/trends/",
      { params: buildAnalyticsParams(filters) }
    );
    return data;
  },
  async peakHours(
    filters?: AnalyticsFilterParams
  ): Promise<AnalyticsPeakHoursResponse> {
    const { data } = await apiClient.get<AnalyticsPeakHoursResponse>(
      "/admin/analytics/peak-hours/",
      { params: buildAnalyticsParams(filters) }
    );
    return data;
  },
  async breakdown(
    filters?: AnalyticsFilterParams
  ): Promise<AnalyticsBreakdownResponse> {
    const { data } = await apiClient.get<AnalyticsBreakdownResponse>(
      "/admin/analytics/breakdown/",
      { params: buildAnalyticsParams(filters) }
    );
    return data;
  },
  async exportCsv(
    filters?: AnalyticsFilterParams & { archive?: boolean }
  ): Promise<{ blob: Blob; filename: string }> {
    const params = buildAnalyticsParams(filters);
    if (filters?.archive) {
      params.archive = "true";
    }
    const response = await apiClient.get<Blob>("/admin/analytics/export/", {
      params,
      responseType: "blob",
    });
    const disposition =
      (response.headers?.["content-disposition"] as string | undefined) ?? "";
    const match = /filename="([^"]+)"/.exec(disposition);
    const filename =
      match?.[1] ??
      `analytics_${filters?.location || "all"}_${filters?.start_date || "report"}.csv`;
    return { blob: response.data, filename };
  },
};

export interface AuditLogFilterParams {
  action?: string;
  entity_type?: string;
}

export const adminAuditLogsApi = {
  async list(filters?: AuditLogFilterParams): Promise<AuditLogRecord[]> {
    const params: Record<string, string> = {};
    if (filters?.action) params.action = filters.action;
    if (filters?.entity_type) params.entity_type = filters.entity_type;
    const { data } = await apiClient.get<PaginatedResponse<AuditLogRecord>>(
      "/admin/audit-logs/",
      { params }
    );
    return data.results;
  },
};

