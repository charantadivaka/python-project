import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, Globe, MapPin } from "lucide-react";
import { Link } from "react-router-dom";

import { fetchLocations } from "../api";

export function LocationsPage() {
  const { data: locations, isLoading, isError } = useQuery({
    queryKey: ["locations"],
    queryFn: fetchLocations,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Branch Locations</h1>
        <p className="mt-1 text-sm text-slate-600">
          Choose a branch to browse available services, specialists, and book an
          appointment.
        </p>
      </div>

      {isLoading && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
          Loading branches...
        </div>
      )}

      {isError && (
        <div
          role="alert"
          className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700"
        >
          Unable to load branches right now. Please try again shortly.
        </div>
      )}

      {locations && locations.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
          No active branches configured yet.
        </div>
      )}

      {locations && locations.length > 0 && (
        <div className="grid gap-6 md:grid-cols-2">
          {locations.map((loc) => (
            <div
              key={loc.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <div>
                <h2 className="text-lg font-semibold text-slate-900">
                  {loc.name}
                </h2>
                {loc.address && (
                  <p className="mt-2 flex items-start gap-2 text-sm text-slate-600">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                    <span>{loc.address}</span>
                  </p>
                )}
                <div className="mt-4 flex flex-wrap gap-3 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
                    <Globe className="h-3.5 w-3.5" />
                    {loc.timezone}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1">
                    <Clock className="h-3.5 w-3.5" />
                    Check-in {loc.checkin_window_minutes}m early
                  </span>
                </div>
              </div>

              <Link
                to={`/locations/${loc.slug}`}
                className="mt-6 inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                View Services &amp; Providers
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
