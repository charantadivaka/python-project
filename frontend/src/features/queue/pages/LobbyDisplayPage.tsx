import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Radio, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import type { QueueBoardSnapshot } from "../../../shared/api/types";
import { useWebSocket } from "../../../shared/hooks/useWebSocket";
import { fetchQueueBoard } from "../api";

interface BoardWsEvent {
  type: "board.snapshot" | "board.update" | "pong";
  payload?: QueueBoardSnapshot;
}

function playCallChime(): void {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const tones = [523.25, 659.25];
    tones.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.15, now + idx * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.14 + 0.3);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.14);
      osc.stop(now + idx * 0.14 + 0.32);
    });
  } catch {
    // Ignore audio context restrictions
  }
}

export function LobbyDisplayPage() {
  const { locationSlug = "" } = useParams();
  const queryClient = useQueryClient();
  const [soundEnabled, setSoundEnabled] = useState(false);
  const soundEnabledRef = useRef(soundEnabled);
  const seenCalledIdsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    soundEnabledRef.current = soundEnabled;
  }, [soundEnabled]);

  const boardQuery = useQuery({
    queryKey: ["lobby-board", locationSlug],
    queryFn: () => fetchQueueBoard(locationSlug),
    enabled: Boolean(locationSlug),
  });

  const handleBoardSnapshot = (snapshot: QueueBoardSnapshot) => {
    const calledIds = snapshot.now_serving
      .filter((entry) => entry.status === "CALLED")
      .map((entry) => entry.id);

    const hasNewCall = calledIds.some(
      (id) => !seenCalledIdsRef.current.has(id)
    );
    seenCalledIdsRef.current = new Set(calledIds);

    if (hasNewCall && soundEnabledRef.current) {
      playCallChime();
    }

    queryClient.cancelQueries({ queryKey: ["lobby-board", locationSlug] });
    queryClient.setQueryData(["lobby-board", locationSlug], snapshot);
  };

  const wsState = useWebSocket<BoardWsEvent>({
    path: locationSlug ? `/queue/${locationSlug}/` : null,
    enabled: Boolean(locationSlug),
    onOpen: (isReconnect) => {
      if (isReconnect) {
        queryClient.invalidateQueries({ queryKey: ["lobby-board", locationSlug] });
      }
    },
    onMessage: (msg) => {
      if (
        (msg.type === "board.snapshot" || msg.type === "board.update") &&
        msg.payload
      ) {
        handleBoardSnapshot(msg.payload);
      }
    },
  });

  if (boardQuery.isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        Loading lobby display...
      </div>
    );
  }

  if (boardQuery.isError || !boardQuery.data) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-950 text-rose-300">
        <p>Branch queue display unavailable.</p>
        <Link to="/locations" className="text-sm text-indigo-400 underline">
          Back to branches
        </Link>
      </div>
    );
  }

  const board = boardQuery.data;

  return (
    <div className="min-h-screen bg-slate-950 px-8 py-6 text-white">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <Link
            to="/locations"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Exit Display
          </Link>
          <h1 className="mt-1 text-3xl font-bold tracking-tight">
            {board.location_name} — Queue Board
          </h1>
          <p className="text-sm text-slate-400">
            {board.queue_date} · {board.timezone} · Active Counters:{" "}
            {board.active_counters}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setSoundEnabled((prev) => !prev)}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold ${
              soundEnabled
                ? "bg-indigo-600 text-white"
                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
            }`}
          >
            {soundEnabled ? (
              <>
                <Volume2 className="h-4 w-4" />
                Chime On
              </>
            ) : (
              <>
                <VolumeX className="h-4 w-4" />
                Chime Muted
              </>
            )}
          </button>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
              wsState === "open"
                ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40"
                : "bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40"
            }`}
          >
            <Radio className="h-3.5 w-3.5" />
            {wsState === "open" ? "Live" : "Syncing"}
          </span>
        </div>
      </header>

      <main className="mt-8 grid gap-8 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <h2 className="text-sm font-semibold uppercase tracking-widest text-indigo-400">
            Now Serving
          </h2>

          {board.now_serving.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-10 text-center text-slate-400">
              Waiting for the next customer to be called.
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {board.now_serving.map((entry) => (
                <div
                  key={entry.id}
                  className={`rounded-2xl border p-6 ${
                    entry.status === "CALLED"
                      ? "border-indigo-500 bg-indigo-950/60 ring-2 ring-indigo-500/40"
                      : "border-slate-800 bg-slate-900"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-4xl font-extrabold tracking-tight">
                      {entry.token_number}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        entry.status === "CALLED"
                          ? "bg-indigo-500 text-white"
                          : "bg-emerald-500/20 text-emerald-300"
                      }`}
                    >
                      {entry.status === "CALLED" ? "CALLED" : "IN SERVICE"}
                    </span>
                  </div>
                  <p className="mt-3 text-base font-medium text-slate-200">
                    {entry.counter_label || entry.provider_name || "Counter"}
                  </p>
                  <p className="text-xs text-slate-400">{entry.service_name}</p>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="space-y-4 lg:col-span-5">
          <h2 className="text-sm font-semibold uppercase tracking-widest text-slate-400">
            Up Next ({board.waiting.length})
          </h2>

          {board.waiting.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
              No customers currently waiting.
            </div>
          ) : (
            <div className="space-y-2.5">
              {board.waiting.slice(0, 10).map((entry) => (
                <div
                  key={entry.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900 px-5 py-3.5"
                >
                  <div className="flex items-center gap-4">
                    <span className="font-mono text-xl font-bold text-indigo-300">
                      {entry.token_number}
                    </span>
                    <div>
                      <p className="text-sm font-medium text-white">
                        {entry.service_name}
                      </p>
                      {entry.priority_score >= 100 && (
                        <span className="text-[11px] font-semibold uppercase tracking-wide text-emerald-400">
                          Scheduled Check-In
                        </span>
                      )}
                    </div>
                  </div>
                  <span className="text-sm font-semibold text-slate-300">
                    ~{entry.estimated_wait_minutes} min
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
