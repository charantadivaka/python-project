import { apiClient } from "../../shared/api/client";
import type {
  NotificationChannel,
  NotificationLogRecord,
  NotificationStatus,
  PaginatedResponse,
} from "../../shared/api/types";

export async function fetchMyNotifications(): Promise<NotificationLogRecord[]> {
  const { data } = await apiClient.get<PaginatedResponse<NotificationLogRecord>>(
    "/notifications/my/"
  );
  return data.results;
}

export async function fetchAdminNotifications(filters?: {
  channel?: NotificationChannel | "";
  status?: NotificationStatus | "";
}): Promise<NotificationLogRecord[]> {
  const params: Record<string, string> = {};
  if (filters?.channel) params.channel = filters.channel;
  if (filters?.status) params.status = filters.status;

  const { data } = await apiClient.get<PaginatedResponse<NotificationLogRecord>>(
    "/admin/notifications/",
    { params }
  );
  return data.results;
}
