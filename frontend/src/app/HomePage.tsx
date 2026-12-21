import { CalendarCheck, Clock, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

import { useAuth } from "../features/auth/useAuth";

export function HomePage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">
        Smart Appointment &amp; Queue Management
      </h1>
      <p className="mt-3 max-w-2xl text-slate-600">
        Multi-branch appointment scheduling and live queue tracking powered by
        React, Django REST Framework, PostgreSQL, Redis, and Celery.
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        <Link
          to="/locations"
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Browse Branches &amp; Services
        </Link>
        {!isAuthenticated ? (
          <Link
            to="/register"
            className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Create Account
          </Link>
        ) : (
          <Link
            to="/book"
            className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Book an Appointment
          </Link>
        )}
      </div>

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
  );
}
