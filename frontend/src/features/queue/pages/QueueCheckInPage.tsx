import { useMutation, useQuery } from "@tanstack/react-query";
import { QrCode, Users } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { extractApiErrorMessage } from "../../../shared/api/client";
import { fetchLocations, fetchLocationServices } from "../../locations/api";
import { checkInAppointment, joinWalkInQueue } from "../api";

export function QueueCheckInPage() {
  const navigate = useNavigate();

  const [referenceCode, setReferenceCode] = useState("");
  const [selectedSlug, setSelectedSlug] = useState("");
  const [selectedServiceId, setSelectedServiceId] = useState("");
  const [error, setError] = useState<string | null>(null);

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

  const walkInServices = (servicesQuery.data ?? []).filter(
    (s) => s.is_walkin_enabled
  );
  const activeServiceId = selectedServiceId || walkInServices[0]?.id || "";

  const checkInMutation = useMutation({
    mutationFn: (code: string) => checkInAppointment(code),
    onSuccess: (ticket) => {
      navigate(`/queue/ticket/${ticket.id}`);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  const walkInMutation = useMutation({
    mutationFn: () =>
      joinWalkInQueue({
        location: activeSlug,
        service: activeServiceId,
      }),
    onSuccess: (ticket) => {
      navigate(`/queue/ticket/${ticket.id}`);
    },
    onError: (err) => setError(extractApiErrorMessage(err)),
  });

  function handleCheckIn(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!referenceCode.trim()) {
      setError("Enter your appointment reference code.");
      return;
    }
    checkInMutation.mutate(referenceCode.trim().toUpperCase());
  }

  function handleWalkIn(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!activeSlug || !activeServiceId) {
      setError("Select a branch and walk-in service.");
      return;
    }
    walkInMutation.mutate();
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Live Queue &amp; Check-In
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Check in for a scheduled appointment or join the live walk-in queue.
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

      <div className="grid gap-6 md:grid-cols-2">
        <form
          onSubmit={handleCheckIn}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="flex items-center gap-2 text-indigo-700">
            <QrCode className="h-5 w-5" />
            <h2 className="text-lg font-semibold text-slate-900">
              Scheduled Check-In
            </h2>
          </div>
          <p className="text-sm text-slate-600">
            Have a confirmed booking? Enter your reference code to receive a
            priority queue token.
          </p>
          <div>
            <label
              htmlFor="checkin-ref"
              className="block text-sm font-medium text-slate-700"
            >
              Reference Code
            </label>
            <input
              id="checkin-ref"
              type="text"
              value={referenceCode}
              onChange={(e) => setReferenceCode(e.target.value)}
              placeholder="APT-9F4K2M"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm uppercase"
            />
          </div>
          <button
            type="submit"
            disabled={checkInMutation.isPending}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {checkInMutation.isPending
              ? "Checking in..."
              : "Check In & Track Queue"}
          </button>
        </form>

        <form
          onSubmit={handleWalkIn}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="flex items-center gap-2 text-indigo-700">
            <Users className="h-5 w-5" />
            <h2 className="text-lg font-semibold text-slate-900">
              Join Walk-In Queue
            </h2>
          </div>
          <p className="text-sm text-slate-600">
            Get a digital queue ticket and track your live wait time from your
            phone.
          </p>

          <div>
            <label
              htmlFor="walkin-branch"
              className="block text-sm font-medium text-slate-700"
            >
              Branch
            </label>
            <select
              id="walkin-branch"
              value={activeSlug}
              onChange={(e) => {
                setSelectedSlug(e.target.value);
                setSelectedServiceId("");
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {(locationsQuery.data ?? []).map((loc) => (
                <option key={loc.id} value={loc.slug}>
                  {loc.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="walkin-service"
              className="block text-sm font-medium text-slate-700"
            >
              Service
            </label>
            <select
              id="walkin-service"
              value={activeServiceId}
              onChange={(e) => setSelectedServiceId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {walkInServices.map((svc) => (
                <option key={svc.id} value={svc.id}>
                  {svc.name} (~{svc.duration_minutes} min)
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={walkInMutation.isPending || !activeServiceId}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {walkInMutation.isPending ? "Joining..." : "Get Queue Ticket"}
          </button>
        </form>
      </div>
    </div>
  );
}
