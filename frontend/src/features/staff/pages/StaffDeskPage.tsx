import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle,
  Monitor,
  PhoneCall,
  Play,
  QrCode,
  Radio,
  RotateCcw,
  SkipForward,
  UserPlus,
  UserX,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { authStorage } from "../../../shared/api/authStorage";
import { extractApiErrorMessage } from "../../../shared/api/client";
import type { QueueBoardSnapshot } from "../../../shared/api/types";
import { useWebSocket } from "../../../shared/hooks/useWebSocket";
import { fetchLocations, fetchLocationServices } from "../../locations/api";
import { checkInAppointment, joinWalkInQueue } from "../../queue/api";
import {
  callNextTicket,
  fetchStaffQueueBoard,
  fetchStaffTodayAppointments,
  performQueueAction,
  type StaffQueueAction,
} from "../api";

interface StaffWsEvent {
  type: "board.snapshot" | "board.update" | "pong";
  payload?: QueueBoardSnapshot;
}

export function StaffDeskPage() {
  const queryClient = useQueryClient();
  const [selectedSlug, setSelectedSlug] = useState("");
  const [counterLabel, setCounterLabel] = useState("Counter 1");
  const [showWalkInForm, setShowWalkInForm] = useState(false);
  const [walkInName, setWalkInName] = useState("");
  const [walkInPhone, setWalkInPhone] = useState("");
  const [walkInServiceId, setWalkInServiceId] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const locationsQuery = useQuery({
    queryKey: ["locations"],
    queryFn: fetchLocations,
  });

  const activeSlug = selectedSlug || locationsQuery.data?.[0]?.slug || "";

  const servicesQuery = useQuery({
    queryKey: ["location-services", activeSlug],
    queryFn: () => fetchLocationServices(activeSlug),
    enabled: Boolean(activeSlug),
  });

  const boardQuery = useQuery({
    queryKey: ["staff-board", activeSlug],
    queryFn: () => fetchStaffQueueBoard(activeSlug),
    enabled: Boolean(activeSlug),
  });

  const appointmentsQuery = useQuery({
    queryKey: ["staff-today-appointments", activeSlug],
    queryFn: () => fetchStaffTodayAppointments(activeSlug),
    enabled: Boolean(activeSlug),
  });

  const token = authStorage.getAccessToken();
  const wsPath =
    activeSlug && token
      ? `/staff/${activeSlug}/?token=${encodeURIComponent(token)}`
      : null;

  const wsState = useWebSocket<StaffWsEvent>({
    path: wsPath,
    enabled: Boolean(wsPath),
    onOpen: (isReconnect) => {
      if (isReconnect) {
        queryClient.invalidateQueries({ queryKey: ["staff-board", activeSlug] });
      }
    },
    onMessage: (msg) => {
      if (
        (msg.type === "board.snapshot" || msg.type === "board.update") &&
        msg.payload
      ) {
        queryClient.cancelQueries({ queryKey: ["staff-board", activeSlug] });
        queryClient.setQueryData(["staff-board", activeSlug], msg.payload);
      }
    },
  });

  function invalidateDesk() {
    queryClient.invalidateQueries({ queryKey: ["staff-board", activeSlug] });
    queryClient.invalidateQueries({
      queryKey: ["staff-today-appointments", activeSlug],
    });
  }

  const callNextMut = useMutation({
    mutationFn: () =>
      callNextTicket(activeSlug, {
        counter_label: counterLabel.trim() || "Counter 1",
      }),
    onSuccess: (entry) => {
      setError(null);
      setFeedback(`Called ${entry.token_number} to ${entry.counter_label || "desk"}.`);
      invalidateDesk();
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const actionMut = useMutation({
    mutationFn: ({
      entryId,
      action,
    }: {
      entryId: string;
      action: StaffQueueAction;
    }) => performQueueAction(entryId, action, counterLabel.trim()),
    onSuccess: (entry) => {
      setError(null);
      setFeedback(`Updated ${entry.token_number} -> ${entry.status}.`);
      invalidateDesk();
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const checkInMut = useMutation({
    mutationFn: (referenceCode: string) => checkInAppointment(referenceCode),
    onSuccess: (entry) => {
      setError(null);
      setFeedback(`Checked in appointment as token ${entry.token_number}.`);
      invalidateDesk();
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const walkInMut = useMutation({
    mutationFn: () => {
      const svcId = walkInServiceId || servicesQuery.data?.[0]?.id || "";
      return joinWalkInQueue({
        location: activeSlug,
        service: svcId,
        customer_name: walkInName.trim(),
        customer_phone: walkInPhone.trim(),
      });
    },
    onSuccess: (entry) => {
      setError(null);
      setWalkInName("");
      setWalkInPhone("");
      setShowWalkInForm(false);
      setFeedback(`Added walk-in ${entry.token_number} (${entry.customer_name}).`);
      invalidateDesk();
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  function handleWalkInSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!walkInName.trim()) {
      setError("Walk-in customer name is required.");
      return;
    }
    walkInMut.mutate();
  }

  const board = boardQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Staff &amp; Provider Desk Console
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Check in scheduled guests, manage walk-ins, and advance live queues.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Desk Branch"
            value={activeSlug}
            onChange={(e) => {
              setSelectedSlug(e.target.value);
              setWalkInServiceId("");
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {(locationsQuery.data ?? []).map((loc) => (
              <option key={loc.id} value={loc.slug}>
                {loc.name}
              </option>
            ))}
          </select>

          <input
            aria-label="Counter Label"
            type="text"
            value={counterLabel}
            onChange={(e) => setCounterLabel(e.target.value)}
            placeholder="Counter 1"
            className="w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          {activeSlug && (
            <Link
              to={`/display/${activeSlug}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Monitor className="h-4 w-4" />
              Lobby Display
            </Link>
          )}

          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              wsState === "open"
                ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                : "bg-amber-50 text-amber-700 ring-1 ring-amber-200"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {wsState === "open" ? "Live" : "Syncing"}
          </span>
        </div>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {feedback}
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

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Pane: Today's Scheduled Appointments */}
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-5">
          <h2 className="text-lg font-semibold text-slate-900">
            Today&apos;s Appointments
          </h2>

          {(appointmentsQuery.data?.length ?? 0) === 0 ? (
            <p className="text-sm text-slate-500">
              No scheduled appointments for today at this branch.
            </p>
          ) : (
            <div className="space-y-3">
              {(appointmentsQuery.data ?? []).map((appt) => (
                <div
                  key={appt.id}
                  className="rounded-xl border border-slate-200 p-4"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-slate-900">
                        {appt.customer_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {appt.service_name} · {appt.provider_name}
                      </p>
                      <p className="mt-1 font-mono text-xs text-slate-600">
                        {appt.reference_code} ·{" "}
                        {new Date(appt.start_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                    </div>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                      {appt.status}
                    </span>
                  </div>

                  {appt.status === "CONFIRMED" && (
                    <button
                      type="button"
                      disabled={checkInMut.isPending}
                      onClick={() => checkInMut.mutate(appt.reference_code)}
                      className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <QrCode className="h-3.5 w-3.5" />
                      Check In
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Right Pane: Live Queue Controls */}
        <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Live Branch Queue
            </h2>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setShowWalkInForm((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <UserPlus className="h-4 w-4" />
                Add Walk-In
              </button>
              <button
                type="button"
                disabled={callNextMut.isPending || !activeSlug}
                onClick={() => callNextMut.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <PhoneCall className="h-4 w-4" />
                Call Next
              </button>
            </div>
          </div>

          {showWalkInForm && (
            <form
              onSubmit={handleWalkInSubmit}
              className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-3"
            >
              <input
                type="text"
                value={walkInName}
                onChange={(e) => setWalkInName(e.target.value)}
                placeholder="Customer Name"
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
              <input
                type="tel"
                value={walkInPhone}
                onChange={(e) => setWalkInPhone(e.target.value)}
                placeholder="+15551234567"
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
              <select
                value={walkInServiceId || servicesQuery.data?.[0]?.id || ""}
                onChange={(e) => setWalkInServiceId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {(servicesQuery.data ?? []).map((svc) => (
                  <option key={svc.id} value={svc.id}>
                    {svc.name}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={walkInMut.isPending}
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 sm:col-span-3"
              >
                Register Walk-In Ticket
              </button>
            </form>
          )}

          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Active / Called ({board?.now_serving.length ?? 0})
            </h3>
            {(board?.now_serving ?? []).map((entry) => (
              <div
                key={entry.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50/50 p-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-lg font-bold text-indigo-700">
                      {entry.token_number}
                    </span>
                    <span className="font-semibold text-slate-900">
                      {entry.customer_name}
                    </span>
                    <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800">
                      {entry.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">
                    {entry.service_name} ·{" "}
                    {entry.counter_label || "Unassigned Counter"}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  {entry.status === "CALLED" && (
                    <>
                      <button
                        type="button"
                        onClick={() =>
                          actionMut.mutate({ entryId: entry.id, action: "start" })
                        }
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Start
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          actionMut.mutate({ entryId: entry.id, action: "recall" })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Recall
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          actionMut.mutate({ entryId: entry.id, action: "skip" })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-50"
                      >
                        <SkipForward className="h-3.5 w-3.5" />
                        Skip
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          actionMut.mutate({
                            entryId: entry.id,
                            action: "no-show",
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                      >
                        <UserX className="h-3.5 w-3.5" />
                        No-Show
                      </button>
                    </>
                  )}
                  {entry.status === "IN_SERVICE" && (
                    <button
                      type="button"
                      onClick={() =>
                        actionMut.mutate({
                          entryId: entry.id,
                          action: "complete",
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <CheckCircle className="h-3.5 w-3.5" />
                      Complete
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Waiting ({board?.waiting.length ?? 0})
            </h3>
            {(board?.waiting ?? []).map((entry) => (
              <div
                key={entry.id}
                className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5 text-sm"
              >
                <div className="flex items-center gap-3">
                  <span className="font-mono font-bold text-slate-900">
                    {entry.token_number}
                  </span>
                  <span className="text-slate-700">{entry.customer_name}</span>
                  <span className="text-xs text-slate-500">
                    {entry.service_name}
                  </span>
                  {entry.priority_score >= 100 && (
                    <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
                      Scheduled
                    </span>
                  )}
                </div>
                <span className="text-xs text-slate-500">
                  ~{entry.estimated_wait_minutes} min
                </span>
              </div>
            ))}
          </div>

          {(board?.skipped.length ?? 0) > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Skipped ({board?.skipped.length ?? 0})
              </h3>
              {(board?.skipped ?? []).map((entry) => (
                <div
                  key={entry.id}
                  className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50/50 px-4 py-2.5 text-sm"
                >
                  <div>
                    <span className="font-mono font-bold text-slate-900">
                      {entry.token_number}
                    </span>{" "}
                    <span className="text-slate-700">{entry.customer_name}</span>
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        actionMut.mutate({ entryId: entry.id, action: "recall" })
                      }
                      className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
                    >
                      Recall
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        actionMut.mutate({
                          entryId: entry.id,
                          action: "no-show",
                        })
                      }
                      className="rounded border border-rose-200 bg-white px-2.5 py-1 text-xs font-medium text-rose-700"
                    >
                      No-Show
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
