import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, Clock, Monitor, Radio, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { extractApiErrorMessage } from "../../../shared/api/client";
import type { QueueEntryRecord, QueueStatus } from "../../../shared/api/types";
import { useWebSocket } from "../../../shared/hooks/useWebSocket";
import { useAuth } from "../../auth/useAuth";
import { cancelQueueTicket, fetchQueueTicket } from "../api";

interface TicketWsEvent {
  type: "ticket.snapshot" | "ticket.update" | "pong";
  payload?: QueueEntryRecord;
}

const STEPS: Array<{ key: QueueStatus; label: string }> = [
  { key: "WAITING", label: "Waiting" },
  { key: "CALLED", label: "Called" },
  { key: "IN_SERVICE", label: "In Service" },
  { key: "COMPLETED", label: "Completed" },
];

export function LiveTicketPage() {
  const { ticketId = "" } = useParams();
  const queryClient = useQueryClient();
  const { isAuthenticated } = useAuth();
  const [error, setError] = useState<string | null>(null);

  const ticketQuery = useQuery({
    queryKey: ["queue-ticket", ticketId],
    queryFn: () => fetchQueueTicket(ticketId),
    enabled: Boolean(ticketId),
  });

  const wsState = useWebSocket<TicketWsEvent>({
    path: ticketId ? `/queue/ticket/${ticketId}/` : null,
    enabled: Boolean(ticketId),
    onOpen: (isReconnect) => {
      if (isReconnect) {
        queryClient.invalidateQueries({ queryKey: ["queue-ticket", ticketId] });
      }
    },
    onMessage: (msg) => {
      if (
        (msg.type === "ticket.snapshot" || msg.type === "ticket.update") &&
        msg.payload
      ) {
        queryClient.cancelQueries({ queryKey: ["queue-ticket", ticketId] });
        queryClient.setQueryData(["queue-ticket", ticketId], msg.payload);
      }
    },
  });

  const cancelMutation = useMutation({
    mutationFn: () => cancelQueueTicket(ticketId),
    onSuccess: (updated) => {
      setError(null);
      queryClient.setQueryData(["queue-ticket", ticketId], updated);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  if (ticketQuery.isLoading) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
        Loading your queue ticket...
      </div>
    );
  }

  if (ticketQuery.isError || !ticketQuery.data) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        Queue ticket not found.
      </div>
    );
  }

  const ticket = ticketQuery.data;
  const currentStepIdx = STEPS.findIndex((s) => s.key === ticket.status);
  const canLeave =
    isAuthenticated &&
    ["WAITING", "CALLED", "SKIPPED"].includes(ticket.status);

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              {ticket.location_name} · {ticket.service_name}
            </p>
            <h1 className="mt-1 font-mono text-4xl font-extrabold tracking-tight text-slate-900">
              {ticket.token_number}
            </h1>
          </div>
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

        {ticket.status === "CALLED" && (
          <div className="mt-6 flex items-center gap-3 rounded-xl border border-indigo-300 bg-indigo-50 p-4 text-indigo-900">
            <BellRing className="h-6 w-6 shrink-0 text-indigo-600" />
            <div>
              <p className="font-bold">It&apos;s your turn!</p>
              <p className="text-sm">
                Please proceed to{" "}
                <span className="font-semibold">
                  {ticket.counter_label || ticket.provider_name || "the counter"}
                </span>
                .
              </p>
            </div>
          </div>
        )}

        {ticket.status === "WAITING" && (
          <div className="mt-6 grid grid-cols-2 gap-4">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <Users className="h-4 w-4" />
                Position in Queue
              </div>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                #{ticket.position}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <Clock className="h-4 w-4" />
                Estimated Wait
              </div>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                ~{ticket.estimated_wait_minutes} min
              </p>
            </div>
          </div>
        )}

        {["SKIPPED", "CANCELLED", "NO_SHOW"].includes(ticket.status) && (
          <div className="mt-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            Current ticket status:{" "}
            <span className="font-semibold">{ticket.status}</span>.
          </div>
        )}

        <div className="mt-6 grid grid-cols-4 gap-2">
          {STEPS.map((step, idx) => {
            const reached = currentStepIdx >= idx;
            return (
              <div
                key={step.key}
                className={`rounded-lg border px-2 py-2 text-center text-xs font-medium ${
                  reached
                    ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 text-slate-400"
                }`}
              >
                {step.label}
              </div>
            );
          })}
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700"
          >
            {error}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <Link
            to={`/display/${ticket.location_slug}`}
            className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:underline"
          >
            <Monitor className="h-4 w-4" />
            View Lobby Board
          </Link>
          {canLeave && (
            <button
              type="button"
              disabled={cancelMutation.isPending}
              onClick={() => cancelMutation.mutate()}
              className="rounded-lg border border-rose-200 px-3.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
            >
              {cancelMutation.isPending ? "Leaving..." : "Leave Queue"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
