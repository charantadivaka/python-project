import { useQuery } from "@tanstack/react-query";
import { Activity, CalendarCheck, Clock, ShieldCheck } from "lucide-react";

import { fetchHealthStatus } from "../shared/api/client";

function HealthBadge() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["system-health"],
    queryFn: fetchHealthStatus,
    retry: false,
  });

  if (isLoading) {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
        <Activity className="h-3.5 w-3.5 animate-pulse" />
        Checking API health...
      </span>
    );
  }

  if (isError || !data || data.status !== "ok") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
        <Activity className="h-3.5 w-3.5" />
        API unreachable or degraded
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800 ring-1 ring-emerald-200">
      <Activity className="h-3.5 w-3.5" />
      API Online (DB: {data.checks.database}, Redis: {data.checks.redis})
    </span>
  );
}

export function App() {
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <CalendarCheck className="h-6 w-6 text-indigo-600" />
            <span className="text-lg font-semibold tracking-tight text-slate-900">
              SmartQueue Platform
            </span>
          </div>
          <HealthBadge />
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Smart Appointment &amp; Queue Management
          </h1>
          <p className="mt-3 max-w-2xl text-slate-600">
            Multi-branch appointment scheduling and live queue tracking powered
            by React, Django REST Framework, PostgreSQL, Redis, and Celery.
          </p>

          <div className="mt-8 grid gap-6 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 p-5">
              <ShieldCheck className="h-5 w-5 text-indigo-600" />
              <h2 className="mt-3 font-semibold text-slate-900">
                Zero Double Bookings
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Atomic slot locking and PostgreSQL exclusion constraints prevent
                overlapping reservations.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 p-5">
              <Clock className="h-5 w-5 text-indigo-600" />
              <h2 className="mt-3 font-semibold text-slate-900">
                Real-Time Queues
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Live WebSocket queue positions, lobby display boards, and dynamic
                wait-time estimates.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 p-5">
              <CalendarCheck className="h-5 w-5 text-indigo-600" />
              <h2 className="mt-3 font-semibold text-slate-900">
                Automated Reminders
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Idempotent Email and SMS alerts triggered via Celery before
                appointments and turns.
              </p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
