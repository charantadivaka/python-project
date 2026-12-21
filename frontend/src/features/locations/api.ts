import { apiClient } from "../../shared/api/client";
import type {
  BranchLocation,
  BranchService,
  PaginatedResponse,
  ProviderProfile,
} from "../../shared/api/types";

export async function fetchLocations(): Promise<BranchLocation[]> {
  const { data } = await apiClient.get<PaginatedResponse<BranchLocation>>(
    "/locations/"
  );
  return data.results;
}

export async function fetchLocationBySlug(slug: string): Promise<BranchLocation> {
  const { data } = await apiClient.get<BranchLocation>(`/locations/${slug}/`);
  return data;
}

export async function fetchLocationServices(
  slug: string
): Promise<BranchService[]> {
  const { data } = await apiClient.get<PaginatedResponse<BranchService>>(
    `/locations/${slug}/services/`
  );
  return data.results;
}

export async function fetchLocationProviders(
  slug: string,
  serviceId?: string
): Promise<ProviderProfile[]> {
  const { data } = await apiClient.get<PaginatedResponse<ProviderProfile>>(
    `/locations/${slug}/providers/`,
    {
      params: serviceId ? { service: serviceId } : undefined,
    }
  );
  return data.results;
}
