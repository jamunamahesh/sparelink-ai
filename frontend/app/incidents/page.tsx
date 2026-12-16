"use client";

import React, { useEffect, useState } from "react";
import { History } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { STATUS_COLORS, formatINR } from "@/lib/utils";
import type { IncidentItem } from "@/types";

export default function IncidentHistoryPage() {
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => setIncidents(r.items));
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <History className="w-6 h-6 text-blue-400" />
            Incident History & State Transition Audit
          </h1>
        </div>
        <div className="space-y-4">
          {incidents.map((inc) => (
            <div key={inc.id} className="cmd-card p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-blue-400 text-sm">{inc.incident_code}</span>
                  <span className={`px-2 py-0.5 rounded border font-semibold ${STATUS_COLORS[inc.status] || ""}`}>{inc.status}</span>
                </div>
                <div className="text-slate-400">
                  Loss Rate: {formatINR(inc.hourly_production_loss)}/hr · Current/Final Loss: <strong className="text-white">{formatINR(inc.current_downtime_loss)}</strong>
                </div>
              </div>
              <div className="text-sm font-semibold text-white">{inc.title}</div>
              <div className="flex flex-wrap gap-2 pt-1">
                {(inc.state_history || []).map((st, idx) => (
                  <span key={idx} className="px-2 py-1 rounded bg-[#0B1220] border border-[#1E304F] font-mono text-[10px] text-slate-300">
                    {String(st.from || "START")} → {String(st.to)}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
