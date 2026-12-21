import { apiClient } from "../../shared/api/client";
import type {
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
