"use client";

import React, { useEffect, useState } from "react";
import { Clock } from "lucide-react";
import { formatINR, formatStopwatch } from "@/lib/utils";

export function LiveDowntimeClock({
  startedAt,
  restartedAt,
  hourlyLoss,
}: {
  startedAt: string;
  restartedAt: string | null;
  hourlyLoss: number;
}) {
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    if (restartedAt) return;
    const timer = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [restartedAt]);

  const startMs = new Date(startedAt).getTime();
  const endMs = restartedAt ? new Date(restartedAt).getTime() : nowMs;
  const elapsedSec = Math.max(0, Math.floor((endMs - startMs) / 1000));
  const liveLoss = (elapsedSec / 3600) * hourlyLoss;

  return (
    <div className="flex items-center gap-4">
      <div className="flex items-center gap-2 font-mono text-xl sm:text-2xl font-bold tabular-nums text-white">
        <Clock className={`w-5 h-5 ${restartedAt ? "text-emerald-400" : "text-red-400 animate-pulse"}`} />
        <span>{formatStopwatch(elapsedSec)}</span>
      </div>
      <div className="text-xs border-l border-[#1E304F] pl-3">
        <div className="text-slate-400">{restartedAt ? "Final Downtime Loss" : "Live Downtime Loss"}</div>
        <div className={`font-bold text-sm tabular-nums ${restartedAt ? "text-emerald-400" : "text-amber-400"}`}>
          {formatINR(liveLoss)}
        </div>
      </div>
    </div>
  );
}
