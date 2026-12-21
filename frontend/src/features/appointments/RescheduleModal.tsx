import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import { CalendarClock, X } from "lucide-react";
import { useState } from "react";

import { extractApiErrorMessage } from "../../shared/api/client";
import type {
  AppointmentRecord,
  AvailableSlot,
  SlotHoldResponse,
} from "../../shared/api/types";
import { acquireSlotHold, fetchAvailableSlots } from "../booking/api";
import { HoldCountdownBanner } from "../booking/HoldCountdownBanner";
import { rescheduleAppointment } from "./api";

interface RescheduleModalProps {
  appointment: AppointmentRecord;
  onClose: () => void;
  onSuccess: (updated: AppointmentRecord) => void;
}

function todayDateInput(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function RescheduleModal({
  appointment,
  onClose,
  onSuccess,
}: RescheduleModalProps) {
  const queryClient = useQueryClient();
  const [date, setDate] = useState(todayDateInput);
  const [selectedSlot, setSelectedSlot] = useState<AvailableSlot | null>(null);
  const [hold, setHold] = useState<SlotHoldResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const slotsQuery = useQuery({
    queryKey: [
      "reschedule-slots",
      appointment.location_slug,
      appointment.service,
      date,
    ],
    queryFn: () =>
      fetchAvailableSlots({
        location: appointment.location_slug,
        service: appointment.service,
        date,
      }),
    enabled: Boolean(appointment.location_slug && appointment.service && date),
  });

  const holdMutation = useMutation({
    mutationFn: (slot: AvailableSlot) =>
      acquireSlotHold({
        provider: slot.provider_id,
        service: appointment.service,
        start_at: slot.start_at,
      }),
    onSuccess: (holdResp, slot) => {
      setError(null);
      setSelectedSlot(slot);
      setHold(holdResp);
    },
    onError: (err) => {
      setSelectedSlot(null);
      setHold(null);
      setError(extractApiErrorMessage(err));
      if (axios.isAxiosError(err) && err.response?.status === 409) {
        queryClient.invalidateQueries({ queryKey: ["reschedule-slots"] });
      }
    },
  });

  const rescheduleMutation = useMutation({
    mutationFn: () => {
      if (!selectedSlot) {
        throw new Error("Select a new time slot first.");
      }
      return rescheduleAppointment(appointment.id, {
        start_at: selectedSlot.start_at,
        provider: selectedSlot.provider_id,
        hold_token: hold?.hold_token ?? null,
      });
    },
    onSuccess: (updated) => {
      onSuccess(updated);
    },
    onError: (err) => {
      setError(extractApiErrorMessage(err));
      if (axios.isAxiosError(err) && err.response?.status === 409) {
        setSelectedSlot(null);
        setHold(null);
        queryClient.invalidateQueries({ queryKey: ["reschedule-slots"] });
      }
    },
  });

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="reschedule-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2 text-indigo-700">
            <CalendarClock className="h-5 w-5" />
            <h2
              id="reschedule-modal-title"
              className="text-lg font-bold text-slate-900"
            >
              Reschedule {appointment.service_name}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close reschedule dialog"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-1 text-xs text-slate-500">
          {appointment.location_name} ({appointment.location_timezone}) ·
          Original appointment stays preserved if a conflict occurs.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700"
          >
            {error}
          </div>
        )}

        {hold && (
          <div className="mt-4">
            <HoldCountdownBanner
              expiresAt={hold.expires_at}
              onExpire={() => {
                setHold(null);
                setSelectedSlot(null);
              }}
            />
          </div>
        )}

        <div className="mt-4">
          <label
            htmlFor="reschedule-date"
            className="block text-sm font-medium text-slate-700"
          >
            Select New Date
          </label>
          <input
            id="reschedule-date"
            type="date"
            min={todayDateInput()}
            value={date}
            onChange={(e) => {
              setDate(e.target.value);
              setSelectedSlot(null);
              setHold(null);
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="mt-4">
          <p className="text-sm font-medium text-slate-700">Available Slots</p>
          {slotsQuery.isLoading && (
            <p className="mt-2 text-sm text-slate-500">Loading slots...</p>
          )}
          {!slotsQuery.isLoading &&
            (slotsQuery.data?.slots.length ?? 0) === 0 && (
              <p className="mt-2 text-sm text-slate-500">
                No slots open on this date.
              </p>
            )}
          <div className="mt-2 grid gap-2 sm:grid-cols-3">
            {(slotsQuery.data?.slots ?? []).map((slot) => {
              const active =
                selectedSlot?.provider_id === slot.provider_id &&
                selectedSlot?.start_at === slot.start_at;
              return (
                <button
                  key={`${slot.provider_id}-${slot.start_at}`}
                  type="button"
                  disabled={holdMutation.isPending}
                  onClick={() => holdMutation.mutate(slot)}
                  className={`rounded-lg border px-3 py-2 text-left text-xs ${
                    active
                      ? "border-indigo-600 bg-indigo-50 ring-1 ring-indigo-600"
                      : "border-slate-200 hover:border-indigo-300"
                  }`}
                >
                  <div className="font-semibold text-slate-900">
                    {slot.local_start} – {slot.local_end}
                  </div>
                  <div className="truncate text-slate-500">
                    {slot.provider_name}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={!selectedSlot || rescheduleMutation.isPending}
            onClick={() => rescheduleMutation.mutate()}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {rescheduleMutation.isPending
              ? "Rescheduling..."
              : "Confirm Reschedule"}
          </button>
        </div>
      </div>
    </div>
  );
}
