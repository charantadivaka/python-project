import { useQuery } from "@tanstack/react-query";
import { Activity, CalendarCheck, LogOut, User as UserIcon } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../features/auth/useAuth";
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
        Checking API...
      </span>
    );
  }

  if (isError || !data || data.status !== "ok") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
        <Activity className="h-3.5 w-3.5" />
        API Offline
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

const navClass = ({ isActive }: { isActive: boolean }) =>
  `text-sm font-medium transition-colors ${
    isActive ? "text-indigo-600" : "text-slate-600 hover:text-slate-900"
  }`;

export function Layout() {
  const { user, isAuthenticated, logout } = useAuth();
  const canAccessStaff =
    user && ["STAFF", "PROVIDER", "ADMIN"].includes(user.role);
  const canAccessAdmin = user?.role === "ADMIN";

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2.5">
              <CalendarCheck className="h-6 w-6 text-indigo-600" />
              <span className="text-lg font-semibold tracking-tight text-slate-900">
                SmartQueue
              </span>
            </Link>
            <nav className="flex items-center gap-5">
              <NavLink to="/" end className={navClass}>
                Home
              </NavLink>
              <NavLink to="/locations" className={navClass}>
                Branches
              </NavLink>
              <NavLink to="/book" className={navClass}>
                Book
              </NavLink>
              <NavLink to="/queue" className={navClass}>
                Live Queue
              </NavLink>
              <NavLink to="/my-appointments" className={navClass}>
                My Appointments
              </NavLink>
              {canAccessStaff && (
                <NavLink to="/staff" className={navClass}>
                  Staff Desk
                </NavLink>
              )}
              {canAccessAdmin && (
                <NavLink to="/admin" className={navClass}>
                  Admin
                </NavLink>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <HealthBadge />
            {isAuthenticated && user ? (
              <div className="flex items-center gap-2">
                <Link
                  to="/profile"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <UserIcon className="h-4 w-4 text-slate-500" />
                  <span>{user.full_name}</span>
                </Link>
                <button
                  type="button"
                  onClick={logout}
                  aria-label="Sign Out"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm text-slate-600 hover:bg-slate-100"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/login"
                  className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
                >
                  Create Account
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-10">
        <Outlet />
      </main>
    </div>
  );
}
