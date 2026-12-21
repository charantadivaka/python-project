import { apiClient } from "../../shared/api/client";
import type {
  AppointmentRecord,
  PaginatedResponse,
} from "../../shared/api/types";

export interface ReschedulePayload {
  start_at: string;
  provider?: string | null;
  hold_token?: string | null;
}

export async function fetchMyAppointments(
  scope: "upcoming" | "past"
): Promise<AppointmentRecord[]> {
  const { data } = await apiClient.get<PaginatedResponse<AppointmentRecord>>(
    "/appointments/my/",
    { params: { scope } }
  );
  return data.results;
}

export async function cancelAppointment(
  id: string,
  reason: string
): Promise<AppointmentRecord> {
  const { data } = await apiClient.post<AppointmentRecord>(
    `/appointments/${id}/cancel/`,
    { reason }
  );
  return data;
}

export async function rescheduleAppointment(
  id: string,
  payload: ReschedulePayload
): Promise<AppointmentRecord> {
  const { data } = await apiClient.post<AppointmentRecord>(
    `/appointments/${id}/reschedule/`,
    payload
  );
  return data;
}
