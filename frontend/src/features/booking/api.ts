import { apiClient } from "../../shared/api/client";
import type {
  AppointmentRecord,
  SlotHoldResponse,
  SlotsResponse,
} from "../../shared/api/types";

export interface SlotsQueryParams {
  location: string;
  service: string;
  date: string;
  provider?: string;
}

export interface AcquireHoldPayload {
  provider: string;
  service: string;
  start_at: string;
}

export interface CreateAppointmentPayload {
  provider: string;
  service: string;
  start_at: string;
  notes?: string;
  hold_token?: string | null;
}

export async function fetchAvailableSlots(
  params: SlotsQueryParams
): Promise<SlotsResponse> {
  const { data } = await apiClient.get<SlotsResponse>("/slots/", {
    params: {
      location: params.location,
      service: params.service,
      date: params.date,
      ...(params.provider ? { provider: params.provider } : {}),
    },
  });
  return data;
}

export async function acquireSlotHold(
  payload: AcquireHoldPayload
): Promise<SlotHoldResponse> {
  const { data } = await apiClient.post<SlotHoldResponse>(
    "/appointments/hold/",
    payload
  );
  return data;
}

export async function createAppointment(
  payload: CreateAppointmentPayload
): Promise<AppointmentRecord> {
  const { data } = await apiClient.post<AppointmentRecord>(
    "/appointments/",
    payload
  );
  return data;
}
