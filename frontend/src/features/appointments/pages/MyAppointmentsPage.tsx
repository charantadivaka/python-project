import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CalendarPlus, Clock, MapPin, QrCode, User } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { extractApiErrorMessage } from "../../../shared/api/client";
import type { AppointmentRecord, AppointmentStatus } from "../../../shared/api/types";
import { checkInAppointment } from "../../queue/api";
import { fetchMyAppointments } from "../api";
import { CancelModal } from "../CancelModal";
import { RescheduleModal } from "../RescheduleModal";

const MODIFIABLE_STATUSES: AppointmentStatus[] = [
  "PENDING",
  "CONFIRMED",
  "CHECKED_IN",
];

function statusBadgeClass(status: AppointmentStatus): string {
  switch (status) {
    case "CONFIRMED":
      return "bg-emerald-50 text-emerald-700 ring-emerald-200";
    case "CHECKED_IN":
    case "IN_SERVICE":
      return "bg-indigo-50 text-indigo-700 ring-indigo-200";
    case "COMPLETED":
      return "bg-slate-100 text-slate-700 ring-slate-200";
    case "CANCELLED":
    case "NO_SHOW":
      return "bg-rose-50 text-rose-700 ring-rose-200";
    default:
      return "bg-amber-50 text-amber-700 ring-amber-200";
  }
}

export function MyAppointmentsPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [scope, setScope] = useState<"upcoming" | "past">("upcoming");
  const [cancelTarget, setCancelTarget] = useState<AppointmentRecord | null>(null);
  const [rescheduleTarget, setRescheduleTarget] =
    useState<AppointmentRecord | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const appointmentsQuery = useQuery({
    queryKey: ["my-appointments", scope],
    queryFn: () => fetchMyAppointments(scope),
  });

  function refreshAll() {
    queryClient.invalidateQueries({ queryKey: ["my-appointments"] });
    queryClient.invalidateQueries({ queryKey: ["available-slots"] });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Appointments</h1>
          <p className="mt-1 text-sm text-slate-600">
            View booking passes, reschedule atomically, or cancel ahead of your
            visit.
          </p>
        </div>
        <Link
          to="/book"
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <CalendarPlus className="h-4 w-4" />
          New Appointment
        </Link>
      </div>

      {banner && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {banner}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
        >
          {error}
        </div>
      )}

      <div className="flex gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setScope("upcoming")}
          className={`rounded-lg px-4 py-2 text-sm font-medium ${
            scope === "upcoming"
              ? "bg-indigo-600 text-white"
              : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
          }`}
        >
          Upcoming
        </button>
        <button
          type="button"
          onClick={() => setScope("past")}
          className={`rounded-lg px-4 py-2 text-sm font-medium ${
            scope === "past"
              ? "bg-indigo-600 text-white"
              : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
          }`}
        >
          Past &amp; Cancelled
        </button>
      </div>

      {appointmentsQuery.isLoading && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-500">
          Loading your appointments...
        </div>
      )}

      {!appointmentsQuery.isLoading &&
        (appointmentsQuery.data?.length ?? 0) === 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
            <p className="text-sm text-slate-600">
              No {scope === "upcoming" ? "upcoming" : "past"} appointments found.
            </p>
            <Link
              to="/book"
              className="mt-4 inline-flex rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Book an Appointment
            </Link>
          </div>
        )}

      <div className="space-y-4">
        {(appointmentsQuery.data ?? []).map((appt) => {
          const canModify =
            scope === "upcoming" && MODIFIABLE_STATUSES.includes(appt.status);
          return (
            <div
              key={appt.id}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h2 className="text-lg font-semibold text-slate-900">
                      {appt.service_name}
                    </h2>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${statusBadgeClass(
                        appt.status
                      )}`}
                    >
                      {appt.status}
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-700">
                      {appt.reference_code}
                    </span>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-600">
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin className="h-4 w-4 text-slate-400" />
                      {appt.location_name}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <User className="h-4 w-4 text-slate-400" />
                      {appt.provider_name}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Calendar className="h-4 w-4 text-slate-400" />
                      {new Date(appt.start_at).toLocaleString()}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Clock className="h-4 w-4 text-slate-400" />
                      {appt.duration_minutes} min ({appt.location_timezone})
                    </span>
                  </div>

                  {appt.notes && (
                    <p className="mt-2 text-xs text-slate-500">
                      Notes: {appt.notes}
                    </p>
                  )}
                </div>

                {canModify && (
                  <div className="flex items-center gap-2">
                    {appt.status === "CONFIRMED" && (
                      <button
                        type="button"
                        onClick={async () => {
                          setError(null);
                          try {
                            const ticket = await checkInAppointment(
                              appt.reference_code
                            );
                            navigate(`/queue/ticket/${ticket.id}`);
                          } catch (err) {
                            setError(extractApiErrorMessage(err));
                          }
                        }}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        <QrCode className="h-3.5 w-3.5" />
                        Check In
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setRescheduleTarget(appt)}
                      className="rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      Reschedule
                    </button>
                    <button
                      type="button"
                      onClick={() => setCancelTarget(appt)}
                      className="rounded-lg border border-rose-200 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                    >
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {cancelTarget && (
        <CancelModal
          appointment={cancelTarget}
          onClose={() => setCancelTarget(null)}
          onSuccess={() => {
            setCancelTarget(null);
            setBanner("Appointment cancelled and slot released.");
            refreshAll();
          }}
        />
      )}

      {rescheduleTarget && (
        <RescheduleModal
          appointment={rescheduleTarget}
          onClose={() => setRescheduleTarget(null)}
          onSuccess={(updated) => {
            setRescheduleTarget(null);
            setBanner(
              `Appointment rescheduled (${updated.reference_code}).`
            );
            refreshAll();
          }}
        />
      )}
    </div>
  );
}
