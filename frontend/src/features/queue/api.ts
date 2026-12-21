import { apiClient } from "../../shared/api/client";
import type {
  QueueBoardSnapshot,
  QueueEntryRecord,
} from "../../shared/api/types";

export interface JoinWalkInPayload {
  location: string;
  service: string;
  customer_name?: string;
  customer_phone?: string;
  provider?: string | null;
}

export async function joinWalkInQueue(
  payload: JoinWalkInPayload
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.post<QueueEntryRecord>(
    "/queues/join/",
    payload
  );
  return data;
}

export async function checkInAppointment(
  referenceCode: string
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.post<QueueEntryRecord>("/queues/checkin/", {
    reference_code: referenceCode,
  });
  return data;
}

export async function fetchQueueTicket(
  ticketId: string
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.get<QueueEntryRecord>(
    `/queues/ticket/${ticketId}/`
  );
  return data;
}

export async function cancelQueueTicket(
  ticketId: string
): Promise<QueueEntryRecord> {
  const { data } = await apiClient.post<QueueEntryRecord>(
    `/queues/ticket/${ticketId}/cancel/`
  );
  return data;
}

export async function fetchQueueBoard(
  locationSlug: string
): Promise<QueueBoardSnapshot> {
  const { data } = await apiClient.get<QueueBoardSnapshot>(
    `/queues/${locationSlug}/board/`
  );
  return data;
}
