import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Clock,
  Download,
  TrendingUp,
  Users,
} from "lucide-react";
import { useState } from "react";

import { extractApiErrorMessage } from "../../../shared/api/client";
import type { BranchLocation } from "../../../shared/api/types";
import { adminAnalyticsApi } from "../api";

interface AdminAnalyticsPanelProps {
  locations: BranchLocation[];
  onFeedback: (msg: string | null) => void;
  onError: (msg: string | null) => void;
}

function isoDateDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

export function AdminAnalyticsPanel({
  locations,
  onFeedback,
  onError,
}: AdminAnalyticsPanelProps) {
  const [startDate, setStartDate] = useState(() => isoDateDaysAgo(13));
  const [endDate, setEndDate] = useState(() => isoDateDaysAgo(0));
  const [locationSlug, setLocationSlug] = useState("");
  const [isExporting, setIsExporting] = useState(false);

  const filters = {
    start_date: startDate,
    end_date: endDate,
    location: locationSlug || undefined,
  };

  const overviewQuery = useQuery({
    queryKey: ["admin-analytics-overview", startDate, endDate, locationSlug],
    queryFn: () => adminAnalyticsApi.overview(filters),
  });

  const trendsQuery = useQuery({
    queryKey: ["admin-analytics-trends", startDate, endDate, locationSlug],
    queryFn: () => adminAnalyticsApi.trends(filters),
  });

  const peakHoursQuery = useQuery({
    queryKey: ["admin-analytics-peak-hours", startDate, endDate, locationSlug],
    queryFn: () => adminAnalyticsApi.peakHours(filters),
  });

  const breakdownQuery = useQuery({
    queryKey: ["admin-analytics-breakdown", startDate, endDate, locationSlug],
    queryFn: () => adminAnalyticsApi.breakdown(filters),
  });

  async function handleExport(archive: boolean) {
    setIsExporting(true);
    onError(null);
    onFeedback(null);
    try {
      const { blob, filename } = await adminAnalyticsApi.exportCsv({
        ...filters,
        archive,
      });
      if (typeof URL.createObjectURL === "function") {
        const objectUrl = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = objectUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(objectUrl);
      }
      onFeedback(
        archive
          ? `Downloaded ${filename} and archived copy to storage.`
          : `Downloaded ${filename}.`
      );
    } catch (err) {
      onError(extractApiErrorMessage(err));
    } finally {
      setIsExporting(false);
    }
  }

  const overview = overviewQuery.data;
  const series = trendsQuery.data?.series ?? [];
  const peakHours = peakHoursQuery.data?.hours ?? [];
  const byService = breakdownQuery.data?.by_service ?? [];
  const byProvider = breakdownQuery.data?.by_provider ?? [];

  const maxDailyTotal = Math.max(
    1,
    ...series.map((pt) => pt.bookings + pt.walkins)
  );
  const maxHourlyTotal = Math.max(1, ...peakHours.map((hr) => hr.total));

  const walkinShare =
    overview && overview.total_queue_entries > 0
      ? Math.round(
          (overview.walkin_queue_entries / overview.total_queue_entries) * 100
        )
      : 0;
  const scheduledShare = overview && overview.total_queue_entries > 0 ? 100 - walkinShare : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label
              htmlFor="analytics-start-date"
              className="block text-xs font-medium text-slate-600"
            >
              Start Date
            </label>
            <input
              id="analytics-start-date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label
              htmlFor="analytics-end-date"
              className="block text-xs font-medium text-slate-600"
            >
              End Date
            </label>
            <input
              id="analytics-end-date"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label
              htmlFor="analytics-branch"
              className="block text-xs font-medium text-slate-600"
            >
              Branch Scope
            </label>
            <select
              id="analytics-branch"
              value={locationSlug}
              onChange={(e) => setLocationSlug(e.target.value)}
              className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All Branches</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.slug}>
                  {loc.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={isExporting}
            onClick={() => handleExport(false)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            Export CSV
          </button>
          <button
            type="button"
            disabled={isExporting}
            onClick={() => handleExport(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            Export & Archive
          </button>
        </div>
      </div>

      {overviewQuery.isLoading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading analytics metrics...
        </div>
      ) : overviewQuery.isError ? (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
        >
          {extractApiErrorMessage(overviewQuery.error)}
        </div>
      ) : overview ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Total Bookings</span>
                <BarChart3 className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="mt-2 text-2xl font-bold text-slate-900">
                {overview.total_appointments}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {overview.completed_appointments} completed ·{" "}
                {overview.confirmed_appointments} confirmed
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Schedule Utilization</span>
                <TrendingUp className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="mt-2 text-2xl font-bold text-slate-900">
                {overview.utilization_percent}%
              </p>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-emerald-500"
                  style={{
                    width: `${Math.min(100, Math.max(0, overview.utilization_percent))}%`,
                  }}
                />
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Avg Wait & Service Time</span>
                <Clock className="h-4 w-4 text-amber-500" />
              </div>
              <p className="mt-2 text-2xl font-bold text-slate-900">
                {overview.avg_wait_minutes} min
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Avg service duration: {overview.avg_service_minutes} min
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>No-Show Rate</span>
                <Activity className="h-4 w-4 text-rose-500" />
              </div>
              <p className="mt-2 text-2xl font-bold text-slate-900">
                {overview.no_show_rate_percent}%
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {overview.no_show_appointments} no-shows ·{" "}
                {overview.cancellation_rate_percent}% cancelled (
                {overview.cancelled_appointments})
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:col-span-2">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Walk-in vs Scheduled Queue Split</span>
                <Users className="h-4 w-4 text-indigo-500" />
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <p className="text-2xl font-bold text-slate-900">
                  {overview.total_queue_entries} total tickets
                </p>
                <p className="text-xs text-slate-600">
                  {overview.scheduled_queue_entries} scheduled ({scheduledShare}%)
                  · {overview.walkin_queue_entries} walk-in ({walkinShare}%)
                </p>
              </div>
              <div className="mt-3 flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="bg-indigo-600"
                  style={{ width: `${scheduledShare}%` }}
                  title={`Scheduled: ${overview.scheduled_queue_entries}`}
                />
                <div
                  className="bg-teal-500"
                  style={{ width: `${walkinShare}%` }}
                  title={`Walk-in: ${overview.walkin_queue_entries}`}
                />
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Daily Bookings & Walk-in Trends
                </h2>
                <div className="flex items-center gap-3 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2.5 w-2.5 rounded-sm bg-indigo-600" />
                    Bookings
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2.5 w-2.5 rounded-sm bg-teal-500" />
                    Walk-ins
                  </span>
                </div>
              </div>

              {series.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">
                  No trend data for this range.
                </p>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {series.map((point) => {
                    const bookingPct = Math.round(
                      (point.bookings / maxDailyTotal) * 100
                    );
                    const walkinPct = Math.round(
                      (point.walkins / maxDailyTotal) * 100
                    );
                    return (
                      <div key={point.date} className="space-y-1">
                        <div className="flex items-center justify-between text-xs text-slate-600">
                          <span className="font-mono">{point.date}</span>
                          <span>
                            {point.bookings} booked · {point.walkins} walk-ins
                          </span>
                        </div>
                        <div className="flex h-3 w-full overflow-hidden rounded bg-slate-100">
                          <div
                            className="bg-indigo-600"
                            style={{ width: `${bookingPct}%` }}
                          />
                          <div
                            className="bg-teal-500"
                            style={{ width: `${walkinPct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">
                Peak Demand Hours (Branch Local Time)
              </h2>
              {peakHours.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">
                  No hourly activity recorded.
                </p>
              ) : (
                <div className="mt-4 grid grid-cols-6 gap-2 sm:grid-cols-8">
                  {peakHours
                    .filter((hr) => hr.hour >= 6 && hr.hour <= 21)
                    .map((hr) => {
                      const intensity = Math.round(
                        (hr.total / maxHourlyTotal) * 100
                      );
                      return (
                        <div
                          key={hr.hour}
                          title={`${hr.label}: ${hr.appointments} booked, ${hr.walkins} walk-in`}
                          className="rounded-lg border border-slate-200 p-2 text-center"
                        >
                          <div className="text-[11px] font-medium text-slate-500">
                            {hr.label}
                          </div>
                          <div className="mt-1 text-sm font-bold text-slate-900">
                            {hr.total}
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                            <div
                              className="h-full rounded-full bg-indigo-600"
                              style={{ width: `${intensity}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                </div>
              )}
            </section>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">
                Service Volume & Estimated Revenue
              </h2>
              {byService.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">
                  No service bookings in selected range.
                </p>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th className="py-2 pr-3">Service</th>
                        <th className="py-2 pr-3">Branch</th>
                        <th className="py-2 pr-3 text-right">Booked</th>
                        <th className="py-2 pr-3 text-right">Completed</th>
                        <th className="py-2 text-right">Est. Revenue</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {byService.map((row) => (
                        <tr key={row.service_id}>
                          <td className="py-2.5 pr-3 font-medium text-slate-900">
                            {row.service_name}
                          </td>
                          <td className="py-2.5 pr-3 text-slate-600">
                            {row.location_name}
                          </td>
                          <td className="py-2.5 pr-3 text-right">
                            {row.bookings}
                          </td>
                          <td className="py-2.5 pr-3 text-right">
                            {row.completed}
                          </td>
                          <td className="py-2.5 text-right font-medium text-emerald-700">
                            ${row.estimated_revenue}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">
                Provider Performance
              </h2>
              {byProvider.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">
                  No provider bookings in selected range.
                </p>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th className="py-2 pr-3">Provider</th>
                        <th className="py-2 pr-3">Branch</th>
                        <th className="py-2 pr-3 text-right">Booked</th>
                        <th className="py-2 pr-3 text-right">Completed</th>
                        <th className="py-2 pr-3 text-right">No-Show</th>
                        <th className="py-2 text-right">Avg Service</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {byProvider.map((row) => (
                        <tr key={row.provider_id}>
                          <td className="py-2.5 pr-3 font-medium text-slate-900">
                            {row.provider_name}
                          </td>
                          <td className="py-2.5 pr-3 text-slate-600">
                            {row.location_name}
                          </td>
                          <td className="py-2.5 pr-3 text-right">
                            {row.total_bookings}
                          </td>
                          <td className="py-2.5 pr-3 text-right">
                            {row.completed_bookings}
                          </td>
                          <td className="py-2.5 pr-3 text-right text-rose-700">
                            {row.no_show_bookings}
                          </td>
                          <td className="py-2.5 text-right text-slate-600">
                            {row.avg_service_minutes} min
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}
