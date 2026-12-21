import { Timer } from "lucide-react";
import { useEffect, useState } from "react";

interface HoldCountdownBannerProps {
  expiresAt: string;
  onExpire?: () => void;
}

function secondsUntil(isoTimestamp: string): number {
  const diffMs = new Date(isoTimestamp).getTime() - Date.now();
  return Math.max(0, Math.floor(diffMs / 1000));
}

export function HoldCountdownBanner({
  expiresAt,
  onExpire,
}: HoldCountdownBannerProps) {
  const [remainingSeconds, setRemainingSeconds] = useState<number>(() =>
    secondsUntil(expiresAt)
  );

  useEffect(() => {
    setRemainingSeconds(secondsUntil(expiresAt));
    const timer = window.setInterval(() => {
      const next = secondsUntil(expiresAt);
      setRemainingSeconds(next);
      if (next <= 0) {
        window.clearInterval(timer);
        onExpire?.();
      }
    }, 1000);

    return () => window.clearInterval(timer);
  }, [expiresAt, onExpire]);

  const mins = String(Math.floor(remainingSeconds / 60)).padStart(2, "0");
  const secs = String(remainingSeconds % 60).padStart(2, "0");

  if (remainingSeconds <= 0) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
        <Timer className="h-4 w-4 shrink-0" />
        Your temporary slot hold has expired. Please re-select a time slot.
      </div>
    );
  }

  return (
    <div className="flex items-center justify-between rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
      <span className="inline-flex items-center gap-2 font-medium">
        <Timer className="h-4 w-4 shrink-0" />
        Slot reserved while you confirm
      </span>
      <span className="font-mono font-semibold">
        {mins}:{secs}
      </span>
    </div>
  );
}
