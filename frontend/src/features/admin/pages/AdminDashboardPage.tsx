import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Bell,
  Building2,
  CalendarClock,
  Layers,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useState, type FormEvent } from "react";

import { extractApiErrorMessage } from "../../../shared/api/client";
import type {
  NotificationChannel,
  NotificationStatus,
} from "../../../shared/api/types";
import { fetchAdminNotifications } from "../../notifications/api";
import {
  adminLocationsApi,
  adminProvidersApi,
  adminServicesApi,
  availabilityRulesApi,
  timeOffApi,
} from "../api";
import { AdminAnalyticsPanel } from "../components/AdminAnalyticsPanel";
import { AdminAuditLogPanel } from "../components/AdminAuditLogPanel";

type AdminTab =
  | "analytics"
  | "branches"
  | "services"
  | "schedules"
  | "notifications"
  | "audit";

const DAY_NAMES = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export function AdminDashboardPage() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<AdminTab>("branches");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Branch form state
  const [locName, setLocName] = useState("");
  const [locSlug, setLocSlug] = useState("");
  const [locAddress, setLocAddress] = useState("");
  const [locTimezone, setLocTimezone] = useState("America/New_York");

  // Service form state
  const [svcLocation, setSvcLocation] = useState("");
  const [svcName, setSvcName] = useState("");
  const [svcDuration, setSvcDuration] = useState("30");
  const [svcPrefix, setSvcPrefix] = useState("A");
  const [svcPrice, setSvcPrice] = useState("40.00");

  // Schedule form state
  const [selectedProviderId, setSelectedProviderId] = useState("");
  const [ruleDay, setRuleDay] = useState("0");
  const [ruleStart, setRuleStart] = useState("09:00");
  const [ruleEnd, setRuleEnd] = useState("17:00");
  const [timeOffStart, setTimeOffStart] = useState("");
  const [timeOffEnd, setTimeOffEnd] = useState("");
  const [timeOffReason, setTimeOffReason] = useState("");
  const [notifChannel, setNotifChannel] = useState<NotificationChannel | "">("");
  const [notifStatus, setNotifStatus] = useState<NotificationStatus | "">("");

  const locationsQuery = useQuery({
    queryKey: ["admin-locations"],
    queryFn: adminLocationsApi.list,
  });

  const servicesQuery = useQuery({
    queryKey: ["admin-services"],
    queryFn: () => adminServicesApi.list(),
  });

  const providersQuery = useQuery({
    queryKey: ["admin-providers"],
    queryFn: () => adminProvidersApi.list(),
  });

  const rulesQuery = useQuery({
    queryKey: ["admin-rules", selectedProviderId || "all"],
    queryFn: () => availabilityRulesApi.list(selectedProviderId || undefined),
    enabled: activeTab === "schedules",
  });

  const timeOffQuery = useQuery({
    queryKey: ["admin-timeoff", selectedProviderId || "all"],
    queryFn: () => timeOffApi.list(selectedProviderId || undefined),
    enabled: activeTab === "schedules",
  });

  const adminNotificationsQuery = useQuery({
    queryKey: ["admin-notifications", notifChannel, notifStatus],
    queryFn: () =>
      fetchAdminNotifications({
        channel: notifChannel,
        status: notifStatus,
      }),
    enabled: activeTab === "notifications",
  });

  const createLocationMut = useMutation({
    mutationFn: (payload: Parameters<typeof adminLocationsApi.create>[0]) =>
      adminLocationsApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-locations"] });
      setLocName("");
      setLocSlug("");
      setLocAddress("");
      setFeedback("Branch created successfully.");
      setError(null);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const deleteLocationMut = useMutation({
    mutationFn: (id: string) => adminLocationsApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-locations"] });
      setFeedback("Branch deleted.");
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const createServiceMut = useMutation({
    mutationFn: (payload: Parameters<typeof adminServicesApi.create>[0]) =>
      adminServicesApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-services"] });
      setSvcName("");
      setFeedback("Service created successfully.");
      setError(null);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const deleteServiceMut = useMutation({
    mutationFn: (id: string) => adminServicesApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-services"] });
      setFeedback("Service deleted.");
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const createRuleMut = useMutation({
    mutationFn: (payload: Parameters<typeof availabilityRulesApi.create>[0]) =>
      availabilityRulesApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-rules"] });
      setFeedback("Availability rule added.");
      setError(null);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const deleteRuleMut = useMutation({
    mutationFn: (id: string) => availabilityRulesApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-rules"] });
      setFeedback("Availability rule removed.");
    },
  });

  const createTimeOffMut = useMutation({
    mutationFn: (payload: Parameters<typeof timeOffApi.create>[0]) =>
      timeOffApi.create(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-timeoff"] });
      setTimeOffReason("");
      setFeedback("Time-off block added.");
      setError(null);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const deleteTimeOffMut = useMutation({
    mutationFn: (id: string) => timeOffApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-timeoff"] });
      setFeedback("Time-off block removed.");
    },
  });

  function handleCreateBranch(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    if (!locName.trim() || !locSlug.trim()) {
      setError("Branch name and slug are required.");
      return;
    }
    createLocationMut.mutate({
      name: locName.trim(),
      slug: locSlug.trim().toLowerCase(),
      address: locAddress.trim(),
      timezone: locTimezone.trim(),
      is_active: true,
    });
  }

  function handleCreateService(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    const branchId = svcLocation || locationsQuery.data?.[0]?.id || "";
    if (!branchId || !svcName.trim()) {
      setError("Branch and service name are required.");
      return;
    }
    createServiceMut.mutate({
      location: branchId,
      name: svcName.trim(),
      duration_minutes: Number(svcDuration),
      queue_prefix: svcPrefix.trim().toUpperCase(),
      price: svcPrice,
    });
  }

  function handleCreateRule(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    const providerId = selectedProviderId || providersQuery.data?.[0]?.id || "";
    if (!providerId) {
      setError("Select a provider first.");
      return;
    }
    createRuleMut.mutate({
      provider: providerId,
      day_of_week: Number(ruleDay),
      start_time: `${ruleStart}:00`,
      end_time: `${ruleEnd}:00`,
      is_active: true,
    });
  }

  function handleCreateTimeOff(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    const providerId = selectedProviderId || providersQuery.data?.[0]?.id || "";
    if (!providerId || !timeOffStart || !timeOffEnd) {
      setError("Provider, start timestamp, and end timestamp are required.");
      return;
    }
    createTimeOffMut.mutate({
      provider: providerId,
      start_at: new Date(timeOffStart).toISOString(),
      end_at: new Date(timeOffEnd).toISOString(),
      reason: timeOffReason.trim(),
    });
  }

  const tabs: Array<{ id: AdminTab; label: string; icon: typeof Building2 }> = [
    { id: "branches", label: "Branches", icon: Building2 },
    { id: "analytics", label: "Analytics", icon: BarChart3 },
    { id: "services", label: "Services", icon: Layers },
    { id: "schedules", label: "Providers & Schedules", icon: CalendarClock },
    { id: "notifications", label: "Notifications", icon: Bell },
    { id: "audit", label: "Audit Logs", icon: ShieldCheck },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Organization Admin Setup
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Monitor utilization analytics, configure branches and services, and inspect audit logs.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveTab(tab.id);
                setError(null);
                setFeedback(null);
              }}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium ${
                active
                  ? "bg-indigo-600 text-white"
                  : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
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

      {activeTab === "branches" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <form
            onSubmit={handleCreateBranch}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="text-lg font-semibold text-slate-900">Add Branch</h2>
            <div>
              <label
                htmlFor="branch-name"
                className="block text-sm font-medium text-slate-700"
              >
                Branch Name
              </label>
              <input
                id="branch-name"
                type="text"
                value={locName}
                onChange={(e) => setLocName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="Westside Clinic"
              />
            </div>
            <div>
              <label
                htmlFor="branch-slug"
                className="block text-sm font-medium text-slate-700"
              >
                URL Slug
              </label>
              <input
                id="branch-slug"
                type="text"
                value={locSlug}
                onChange={(e) => setLocSlug(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="westside"
              />
            </div>
            <div>
              <label
                htmlFor="branch-address"
                className="block text-sm font-medium text-slate-700"
              >
                Address
              </label>
              <input
                id="branch-address"
                type="text"
                value={locAddress}
                onChange={(e) => setLocAddress(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label
                htmlFor="branch-timezone"
                className="block text-sm font-medium text-slate-700"
              >
                IANA Timezone
              </label>
              <input
                id="branch-timezone"
                type="text"
                value={locTimezone}
                onChange={(e) => setLocTimezone(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={createLocationMut.isPending}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Create Branch
            </button>
          </form>

          <div className="space-y-3 lg:col-span-2">
            {(locationsQuery.data ?? []).map((loc) => (
              <div
                key={loc.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <p className="font-semibold text-slate-900">{loc.name}</p>
                  <p className="text-xs text-slate-500">
                    /{loc.slug} · {loc.timezone}
                  </p>
                </div>
                <button
                  type="button"
                  aria-label={`Delete ${loc.name}`}
                  onClick={() => deleteLocationMut.mutate(loc.id)}
                  className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "services" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <form
            onSubmit={handleCreateService}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="text-lg font-semibold text-slate-900">Add Service</h2>
            <div>
              <label
                htmlFor="svc-branch"
                className="block text-sm font-medium text-slate-700"
              >
                Branch
              </label>
              <select
                id="svc-branch"
                value={svcLocation || locationsQuery.data?.[0]?.id || ""}
                onChange={(e) => setSvcLocation(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {(locationsQuery.data ?? []).map((loc) => (
                  <option key={loc.id} value={loc.id}>
                    {loc.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label
                htmlFor="svc-name"
                className="block text-sm font-medium text-slate-700"
              >
                Service Name
              </label>
              <input
                id="svc-name"
                type="text"
                value={svcName}
                onChange={(e) => setSvcName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <label
                  htmlFor="svc-duration"
                  className="block text-xs font-medium text-slate-700"
                >
                  Minutes
                </label>
                <input
                  id="svc-duration"
                  type="number"
                  min={5}
                  value={svcDuration}
                  onChange={(e) => setSvcDuration(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
              </div>
              <div>
                <label
                  htmlFor="svc-prefix"
                  className="block text-xs font-medium text-slate-700"
                >
                  Prefix
                </label>
                <input
                  id="svc-prefix"
                  type="text"
                  maxLength={5}
                  value={svcPrefix}
                  onChange={(e) => setSvcPrefix(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
              </div>
              <div>
                <label
                  htmlFor="svc-price"
                  className="block text-xs font-medium text-slate-700"
                >
                  Price
                </label>
                <input
                  id="svc-price"
                  type="text"
                  value={svcPrice}
                  onChange={(e) => setSvcPrice(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={createServiceMut.isPending}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Create Service
            </button>
          </form>

          <div className="space-y-3 lg:col-span-2">
            {(servicesQuery.data ?? []).map((svc) => (
              <div
                key={svc.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <p className="font-semibold text-slate-900">{svc.name}</p>
                  <p className="text-xs text-slate-500">
                    {svc.location_name} · {svc.duration_minutes}m · Prefix{" "}
                    {svc.queue_prefix} · ${svc.price}
                  </p>
                </div>
                <button
                  type="button"
                  aria-label={`Delete ${svc.name}`}
                  onClick={() => deleteServiceMut.mutate(svc.id)}
                  className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "schedules" && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <label
              htmlFor="schedule-provider"
              className="block text-sm font-medium text-slate-700"
            >
              Select Provider
            </label>
            <select
              id="schedule-provider"
              value={selectedProviderId || providersQuery.data?.[0]?.id || ""}
              onChange={(e) => setSelectedProviderId(e.target.value)}
              className="mt-1 max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {(providersQuery.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name} ({p.location_name})
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">
                Weekly Availability
              </h2>
              <form onSubmit={handleCreateRule} className="grid grid-cols-3 gap-2">
                <select
                  value={ruleDay}
                  onChange={(e) => setRuleDay(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
                >
                  {DAY_NAMES.map((day, idx) => (
                    <option key={day} value={idx}>
                      {day}
                    </option>
                  ))}
                </select>
                <input
                  type="time"
                  value={ruleStart}
                  onChange={(e) => setRuleStart(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2 py-2 text-sm"
                />
                <input
                  type="time"
                  value={ruleEnd}
                  onChange={(e) => setRuleEnd(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="col-span-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  Add Weekly Window
                </button>
              </form>

              <div className="space-y-2">
                {(rulesQuery.data ?? []).map((rule) => (
                  <div
                    key={rule.id}
                    className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-sm"
                  >
                    <span>
                      {rule.day_name}: {rule.start_time.slice(0, 5)} –{" "}
                      {rule.end_time.slice(0, 5)}
                    </span>
                    <button
                      type="button"
                      onClick={() => deleteRuleMut.mutate(rule.id)}
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">
                Time-Off Blocks
              </h2>
              <form onSubmit={handleCreateTimeOff} className="space-y-2">
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="datetime-local"
                    value={timeOffStart}
                    onChange={(e) => setTimeOffStart(e.target.value)}
                    className="rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  />
                  <input
                    type="datetime-local"
                    value={timeOffEnd}
                    onChange={(e) => setTimeOffEnd(e.target.value)}
                    className="rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  />
                </div>
                <input
                  type="text"
                  value={timeOffReason}
                  onChange={(e) => setTimeOffReason(e.target.value)}
                  placeholder="Reason (optional)"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="submit"
                  className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                >
                  Add Time-Off
                </button>
              </form>

              <div className="space-y-2">
                {(timeOffQuery.data ?? []).map((block) => (
                  <div
                    key={block.id}
                    className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                  >
                    <span>
                      {new Date(block.start_at).toLocaleString()} –{" "}
                      {new Date(block.end_at).toLocaleString()}{" "}
                      {block.reason ? `(${block.reason})` : ""}
                    </span>
                    <button
                      type="button"
                      onClick={() => deleteTimeOffMut.mutate(block.id)}
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === "notifications" && (
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Notification Delivery Logs
            </h2>
            <div className="flex gap-2">
              <select
                aria-label="Filter Channel"
                value={notifChannel}
                onChange={(e) =>
                  setNotifChannel(e.target.value as NotificationChannel | "")
                }
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              >
                <option value="">All Channels</option>
                <option value="EMAIL">Email</option>
                <option value="SMS">SMS</option>
              </select>
              <select
                aria-label="Filter Status"
                value={notifStatus}
                onChange={(e) =>
                  setNotifStatus(e.target.value as NotificationStatus | "")
                }
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              >
                <option value="">All Statuses</option>
                <option value="SENT">Sent</option>
                <option value="FAILED">Failed</option>
                <option value="PENDING">Pending</option>
                <option value="SKIPPED">Skipped</option>
              </select>
            </div>
          </div>

          {(adminNotificationsQuery.data?.length ?? 0) === 0 ? (
            <p className="text-sm text-slate-500">No matching notification logs.</p>
          ) : (
            <div className="space-y-2.5">
              {(adminNotificationsQuery.data ?? []).map((log) => (
                <div
                  key={log.id}
                  className="rounded-xl border border-slate-200 p-4 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                        {log.channel}
                      </span>
                      <span className="font-semibold text-slate-900">
                        {log.event_type}
                      </span>
                      <span className="text-xs text-slate-500">
                        → {log.recipient_address}
                      </span>
                    </div>
                    <span
                      className={`text-xs font-semibold ${
                        log.status === "SENT"
                          ? "text-emerald-700"
                          : log.status === "FAILED"
                            ? "text-rose-700"
                            : "text-slate-600"
                      }`}
                    >
                      {log.status}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{log.body}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "analytics" && (
        <AdminAnalyticsPanel
          locations={locationsQuery.data ?? []}
          onFeedback={setFeedback}
          onError={setError}
        />
      )}

      {activeTab === "audit" && <AdminAuditLogPanel />}
    </div>
  );
}
