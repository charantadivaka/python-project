import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { useState, type FormEvent } from "react";

import { extractApiErrorMessage } from "../../../shared/api/client";
import { fetchMyNotifications } from "../../notifications/api";
import { useAuth } from "../useAuth";

export function ProfilePage() {
  const { user, updateProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [phoneNumber, setPhoneNumber] = useState(user?.phone_number ?? "");
  const [timezone, setTimezone] = useState(user?.timezone ?? "UTC");
  const [emailOptIn, setEmailOptIn] = useState(
    user?.email_notifications_enabled ?? true
  );
  const [smsOptIn, setSmsOptIn] = useState(user?.sms_notifications_enabled ?? true);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const notificationsQuery = useQuery({
    queryKey: ["my-notifications"],
    queryFn: fetchMyNotifications,
    enabled: Boolean(user),
  });

  if (!user) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setStatusMessage(null);
    setSaving(true);
    try {
      await updateProfile({
        full_name: fullName.trim(),
        phone_number: phoneNumber.trim(),
        timezone: timezone.trim(),
        email_notifications_enabled: emailOptIn,
        sms_notifications_enabled: smsOptIn,
      });
      setStatusMessage("Profile and notification preferences saved.");
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Account Profile</h1>
          <p className="text-sm text-slate-600">{user.email}</p>
        </div>
        <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
          {user.role}
        </span>
      </div>

      {statusMessage && (
        <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {statusMessage}
        </div>
      )}
      {error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <div>
          <label
            htmlFor="profile-name"
            className="block text-sm font-medium text-slate-700"
          >
            Full Name
          </label>
          <input
            id="profile-name"
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="profile-phone"
              className="block text-sm font-medium text-slate-700"
            >
              Mobile Number (E.164)
            </label>
            <input
              id="profile-phone"
              type="tel"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label
              htmlFor="profile-timezone"
              className="block text-sm font-medium text-slate-700"
            >
              IANA Timezone
            </label>
            <input
              id="profile-timezone"
              type="text"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div className="space-y-2 pt-2 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={emailOptIn}
              onChange={(e) => setEmailOptIn(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Email reminders enabled
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={smsOptIn}
              onChange={(e) => setSmsOptIn(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            SMS reminders &amp; live queue alerts enabled
          </label>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {saving ? "Saving..." : "Save Changes"}
        </button>
      </form>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-2">
          <Bell className="h-5 w-5 text-indigo-600" />
          <h2 className="text-lg font-semibold text-slate-900">
            Recent Notifications
          </h2>
        </div>

        {(notificationsQuery.data?.length ?? 0) === 0 ? (
          <p className="mt-3 text-sm text-slate-500">
            No Email or SMS alerts sent yet.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {(notificationsQuery.data ?? []).map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-slate-200 p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                      {item.channel}
                    </span>
                    <span className="font-medium text-slate-900">
                      {item.subject || item.event_type}
                    </span>
                  </div>
                  <span className="text-xs font-semibold text-emerald-700">
                    {item.status}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-600">{item.body}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
