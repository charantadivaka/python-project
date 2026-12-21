import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarPlus, MapPin, UserCheck } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  fetchLocationBySlug,
  fetchLocationProviders,
  fetchLocationServices,
} from "../api";

export function LocationDetailPage() {
  const { slug = "" } = useParams();
  const [selectedServiceId, setSelectedServiceId] = useState<string | undefined>(
    undefined
  );

  const locationQuery = useQuery({
    queryKey: ["location", slug],
    queryFn: () => fetchLocationBySlug(slug),
    enabled: Boolean(slug),
  });

  const servicesQuery = useQuery({
    queryKey: ["location-services", slug],
    queryFn: () => fetchLocationServices(slug),
    enabled: Boolean(slug),
  });

  const providersQuery = useQuery({
    queryKey: ["location-providers", slug, selectedServiceId ?? "all"],
    queryFn: () => fetchLocationProviders(slug, selectedServiceId),
    enabled: Boolean(slug),
  });

  if (locationQuery.isLoading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
        Loading branch details...
      </div>
    );
  }

  if (locationQuery.isError || !locationQuery.data) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        Branch not found.{" "}
        <Link to="/locations" className="font-semibold underline">
          Back to branches
        </Link>
      </div>
    );
  }

  const branch = locationQuery.data;

  return (
    <div className="space-y-8">
      <div>
        <Link
          to="/locations"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          All Branches
        </Link>
        <div className="mt-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">{branch.name}</h1>
          {branch.address && (
            <p className="mt-1 flex items-center gap-2 text-sm text-slate-600">
              <MapPin className="h-4 w-4 text-slate-400" />
              {branch.address}
            </p>
          )}
          <p className="mt-2 text-xs text-slate-500">
            Timezone: {branch.timezone} · Walk-in queue cap:{" "}
            {branch.max_walkin_queue_size}
          </p>
        </div>
      </div>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">
            Available Services
          </h2>
          {selectedServiceId && (
            <button
              type="button"
              onClick={() => setSelectedServiceId(undefined)}
              className="text-xs font-medium text-indigo-600 hover:underline"
            >
              Show all providers
            </button>
          )}
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {(servicesQuery.data ?? []).map((svc) => {
            const isSelected = selectedServiceId === svc.id;
            return (
              <div
                key={svc.id}
                className={`rounded-xl border bg-white p-5 shadow-sm transition ${
                  isSelected
                    ? "border-indigo-500 ring-1 ring-indigo-500"
                    : "border-slate-200"
                }`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h3 className="font-semibold text-slate-900">{svc.name}</h3>
                    {svc.description && (
                      <p className="mt-1 text-sm text-slate-600">
                        {svc.description}
                      </p>
                    )}
                  </div>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
                    ${svc.price}
                  </span>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <span className="text-xs text-slate-500">
                    {svc.duration_minutes} min · Queue {svc.queue_prefix}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setSelectedServiceId(isSelected ? undefined : svc.id)
                      }
                      className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {isSelected ? "Filtered" : "Filter Providers"}
                    </button>
                    <Link
                      to={`/book?location=${branch.slug}&service=${svc.id}`}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <CalendarPlus className="h-3.5 w-3.5" />
                      Book
                    </Link>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold text-slate-900">
          Specialists &amp; Providers
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(providersQuery.data ?? []).map((provider) => (
            <div
              key={provider.id}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-slate-900">
                  {provider.display_name}
                </h3>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                  <UserCheck className="h-3 w-3" />
                  {provider.current_status}
                </span>
              </div>
              {provider.bio && (
                <p className="mt-2 text-sm text-slate-600">{provider.bio}</p>
              )}
              <p className="mt-3 text-xs text-slate-500">
                Walk-ins: {provider.is_accepting_walkins ? "Accepted" : "Scheduled only"}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
