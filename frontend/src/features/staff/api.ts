import { apiClient } from "../../shared/api/client";
import type {
  AppointmentRecord,
  QueueBoardSnapshot,
  QueueEntryRecord,
} from "../../shared/api/types";

export type StaffQueueAction = "start" | "complete" | "skip" | "recall" | "no-show";

export async function fetchStaffQueueBoard(
  locationSlug: string
): Promise<QueueBoardSnapshot> {
  const { data } = await apiClient.get<QueueBoardSnapshot>(
    `/staff/queues/${locationSlug}/`
  );
  return data;
}

export async function fetchStaffTodayAppointments(
  locationSlug: string
): Promise<AppointmentRecord[]> {
  const { data } = await apiClient.get<{ results: AppointmentRecord[] }>(
    `/staff/appointments/${locationSlug}/`
  );
  return data.results;
}

export async function callNextTicket(
  locationSlug: string,
  payload: { service?: string | null; counter_label?: string }
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.post<QueueEntryRecord>(
    `/staff/queues/${locationSlug}/call-next/`,
    payload
  );
  return data;
}

export async function performQueueAction(
  entryId: string,
  action: StaffQueueAction,
  counterLabel?: string
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.post<QueueEntryRecord>(
    `/staff/queues/${entryId}/${action}/`,
    counterLabel ? { counter_label: counterLabel } : {}
  );
  return data;
}
