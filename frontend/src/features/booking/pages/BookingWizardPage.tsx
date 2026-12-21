import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import { CalendarCheck, CheckCircle2, Clock, RefreshCw } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { extractApiErrorMessage } from "../../../shared/api/client";
import type {
  AppointmentRecord,
  AvailableSlot,
  SlotHoldResponse,
} from "../../../shared/api/types";
import {
  fetchLocationProviders,
  fetchLocations,
  fetchLocationServices,
} from "../../locations/api";
import { acquireSlotHold, createAppointment, fetchAvailableSlots } from "../api";
import { HoldCountdownBanner } from "../HoldCountdownBanner";

function todayDateInput(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function BookingWizardPage() {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();

  const [selectedSlug, setSelectedSlug] = useState(
    () => searchParams.get("location") ?? ""
  );
  const [selectedServiceId, setSelectedServiceId] = useState(
    () => searchParams.get("service") ?? ""
  );
  const [selectedProviderId, setSelectedProviderId] = useState("");
  const [selectedDate, setSelectedDate] = useState(todayDateInput);

  const [selectedSlot, setSelectedSlot] = useState<AvailableSlot | null>(null);
  const [activeHold, setActiveHold] = useState<SlotHoldResponse | null>(null);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState<AppointmentRecord | null>(null);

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

  const activeServiceId =
    selectedServiceId || servicesQuery.data?.[0]?.id || "";

  const providersQuery = useQuery({
    queryKey: ["location-providers", activeSlug, activeServiceId || "all"],
    queryFn: () =>
      fetchLocationProviders(activeSlug, activeServiceId || undefined),
    enabled: Boolean(activeSlug),
  });

  const slotsQuery = useQuery({
    queryKey: [
      "available-slots",
      activeSlug,
      activeServiceId,
      selectedDate,
      selectedProviderId || "any",
    ],
    queryFn: () =>
      fetchAvailableSlots({
        location: activeSlug,
        service: activeServiceId,
        date: selectedDate,
        provider: selectedProviderId || undefined,
      }),
    enabled: Boolean(activeSlug && activeServiceId && selectedDate),
  });

  const holdMutation = useMutation({
    mutationFn: (slot: AvailableSlot) =>
      acquireSlotHold({
        provider: slot.provider_id,
        service: activeServiceId,
        start_at: slot.start_at,
      }),
    onSuccess: (hold, slot) => {
      setError(null);
      setSelectedSlot(slot);
      setActiveHold(hold);
    },
    onError: (err) => {
      setSelectedSlot(null);
      setActiveHold(null);
      setError(extractApiErrorMessage(err));
      if (axios.isAxiosError(err) && err.response?.status === 409) {
        queryClient.invalidateQueries({ queryKey: ["available-slots"] });
      }
    },
  });

  const confirmMutation = useMutation({
    mutationFn: () => {
      if (!selectedSlot) {
        throw new Error("Please select an available slot first.");
      }
      return createAppointment({
        provider: selectedSlot.provider_id,
        service: activeServiceId,
        start_at: selectedSlot.start_at,
        notes: notes.trim(),
        hold_token: activeHold?.hold_token ?? null,
      });
    },
    onSuccess: (appointment) => {
      setError(null);
      setConfirmed(appointment);
      setActiveHold(null);
      setSelectedSlot(null);
      queryClient.invalidateQueries({ queryKey: ["available-slots"] });
      queryClient.invalidateQueries({ queryKey: ["my-appointments"] });
    },
    onError: (err) => {
      setError(extractApiErrorMessage(err));
      if (axios.isAxiosError(err) && err.response?.status === 409) {
        setActiveHold(null);
        setSelectedSlot(null);
        queryClient.invalidateQueries({ queryKey: ["available-slots"] });
      }
    },
  });

  function resetSelection() {
    setSelectedSlot(null);
    setActiveHold(null);
    setError(null);
  }

  function handleConfirm(e: FormEvent) {
    e.preventDefault();
    if (!selectedSlot) {
      setError("Please select an available time slot.");
      return;
    }
    confirmMutation.mutate();
  }

  if (confirmed) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-emerald-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3 text-emerald-700">
          <CheckCircle2 className="h-7 w-7" />
          <h1 className="text-2xl font-bold text-slate-900">
            Appointment Confirmed
          </h1>
        </div>
        <p className="mt-2 text-sm text-slate-600">
          Your booking is locked in. We will send automated Email &amp; SMS
          reminders before your visit.
        </p>

        <div className="mt-6 space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm">
          <div className="flex justify-between">
            <span className="text-slate-500">Reference Code</span>
            <span className="font-mono font-bold text-indigo-700">
              {confirmed.reference_code}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Branch</span>
            <span className="font-medium text-slate-900">
              {confirmed.location_name}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Service</span>
            <span className="font-medium text-slate-900">
              {confirmed.service_name} ({confirmed.duration_minutes}m)
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Provider</span>
            <span className="font-medium text-slate-900">
              {confirmed.provider_name}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Start Time</span>
            <span className="font-medium text-slate-900">
              {new Date(confirmed.start_at).toLocaleString()}
            </span>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to="/my-appointments"
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            View My Appointments
          </Link>
          <button
            type="button"
            onClick={() => {
              setConfirmed(null);
              setNotes("");
            }}
            className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Book Another
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Book an Appointment
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Select a branch, service, provider, and live available time slot.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
        >
          {error}
        </div>
      )}

      {activeHold && (
        <HoldCountdownBanner
          expiresAt={activeHold.expires_at}
          onExpire={() => {
            setActiveHold(null);
            setSelectedSlot(null);
            queryClient.invalidateQueries({ queryKey: ["available-slots"] });
          }}
        />
      )}

      <div className="grid gap-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:grid-cols-2">
        <div>
          <label
            htmlFor="book-branch"
            className="block text-sm font-medium text-slate-700"
          >
            1. Branch Location
          </label>
          <select
            id="book-branch"
            value={activeSlug}
            onChange={(e) => {
              setSelectedSlug(e.target.value);
              setSelectedServiceId("");
              setSelectedProviderId("");
              resetSelection();
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {(locationsQuery.data ?? []).map((loc) => (
              <option key={loc.id} value={loc.slug}>
                {loc.name} ({loc.timezone})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="book-service"
            className="block text-sm font-medium text-slate-700"
          >
            2. Service
          </label>
          <select
            id="book-service"
            value={activeServiceId}
            onChange={(e) => {
              setSelectedServiceId(e.target.value);
              setSelectedProviderId("");
              resetSelection();
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {(servicesQuery.data ?? []).map((svc) => (
              <option key={svc.id} value={svc.id}>
                {svc.name} ({svc.duration_minutes} min · ${svc.price})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="book-provider"
            className="block text-sm font-medium text-slate-700"
          >
            3. Specialist / Provider
          </label>
          <select
            id="book-provider"
            value={selectedProviderId}
            onChange={(e) => {
              setSelectedProviderId(e.target.value);
              resetSelection();
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Any Available Specialist</option>
            {(providersQuery.data ?? []).map((prov) => (
              <option key={prov.id} value={prov.id}>
                {prov.display_name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="book-date"
            className="block text-sm font-medium text-slate-700"
          >
            4. Date
          </label>
          <input
            id="book-date"
            type="date"
            min={todayDateInput()}
            value={selectedDate}
            onChange={(e) => {
              setSelectedDate(e.target.value);
              resetSelection();
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
              <Clock className="h-5 w-5 text-indigo-600" />
              Available Time Slots
            </h2>
            {slotsQuery.data && (
              <p className="text-xs text-slate-500">
                Showing branch local times ({slotsQuery.data.timezone})
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={() => slotsQuery.refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        {slotsQuery.isLoading && (
          <p className="mt-4 text-sm text-slate-500">Loading available slots...</p>
        )}

        {!slotsQuery.isLoading && (slotsQuery.data?.slots.length ?? 0) === 0 && (
          <p className="mt-4 text-sm text-slate-500">
            No open slots for this date. Try another date or provider.
          </p>
        )}

        <div className="mt-4 grid gap-3 sm:grid-cols-3 md:grid-cols-4">
          {(slotsQuery.data?.slots ?? []).map((slot) => {
            const isSelected =
              selectedSlot?.provider_id === slot.provider_id &&
              selectedSlot?.start_at === slot.start_at;
            return (
              <button
                key={`${slot.provider_id}-${slot.start_at}`}
                type="button"
                disabled={holdMutation.isPending}
                onClick={() => holdMutation.mutate(slot)}
                className={`rounded-xl border px-3 py-2.5 text-left transition ${
                  isSelected
                    ? "border-indigo-600 bg-indigo-50 ring-1 ring-indigo-600"
                    : "border-slate-200 hover:border-indigo-300 hover:bg-slate-50"
                }`}
              >
                <div className="text-sm font-semibold text-slate-900">
                  {slot.local_start} – {slot.local_end}
                </div>
                <div className="mt-0.5 truncate text-xs text-slate-500">
                  {slot.provider_name}
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {selectedSlot && (
        <form
          onSubmit={handleConfirm}
          className="space-y-4 rounded-2xl border border-indigo-200 bg-white p-6 shadow-sm"
        >
          <div className="flex items-center gap-2 text-slate-900">
            <CalendarCheck className="h-5 w-5 text-indigo-600" />
            <h2 className="text-lg font-semibold">Confirm Booking</h2>
          </div>
          <p className="text-sm text-slate-600">
            {selectedSlot.local_start} – {selectedSlot.local_end} with{" "}
            <span className="font-semibold">{selectedSlot.provider_name}</span>
          </p>
          <div>
            <label
              htmlFor="booking-notes"
              className="block text-sm font-medium text-slate-700"
            >
              Notes (Optional)
            </label>
            <textarea
              id="booking-notes"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Any symptoms, questions, or preparation notes..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={confirmMutation.isPending}
            className="rounded-lg bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {confirmMutation.isPending
              ? "Confirming..."
              : "Confirm Appointment"}
          </button>
        </form>
      )}
    </div>
  );
}
