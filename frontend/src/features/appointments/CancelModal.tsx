import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, X } from "lucide-react";
import { useState, type FormEvent } from "react";

import { extractApiErrorMessage } from "../../shared/api/client";
import type { AppointmentRecord } from "../../shared/api/types";
import { cancelAppointment } from "./api";

interface CancelModalProps {
  appointment: AppointmentRecord;
  onClose: () => void;
  onSuccess: () => void;
}

export function CancelModal({
  appointment,
  onClose,
  onSuccess,
}: CancelModalProps) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => cancelAppointment(appointment.id, reason.trim()),
    onSuccess: () => {
      onSuccess();
    },
    onError: (err) => {
      setError(extractApiErrorMessage(err));
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    mutation.mutate();
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="cancel-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2 text-rose-700">
            <AlertTriangle className="h-5 w-5" />
            <h2 id="cancel-modal-title" className="text-lg font-bold text-slate-900">
              Cancel Appointment
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close cancel dialog"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-3 text-sm text-slate-600">
          Are you sure you want to cancel{" "}
          <span className="font-semibold text-slate-900">
            {appointment.service_name}
          </span>{" "}
          with {appointment.provider_name} ({appointment.reference_code})?
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label
              htmlFor="cancel-reason"
              className="block text-sm font-medium text-slate-700"
            >
              Reason (Optional)
            </label>
            <input
              id="cancel-reason"
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Schedule conflict, feeling better..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Keep Booking
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
            >
              {mutation.isPending ? "Cancelling..." : "Confirm Cancellation"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
