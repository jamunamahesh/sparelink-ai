"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, LifeBuoy, Wrench, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { STATUS_COLORS, formatINR } from "@/lib/utils";
import type { IncidentItem, MatchResultItem } from "@/types";

interface RescueReport {
  overall_status: string;
  safety_notice: string;
  repair_and_manufacturing_workshops: Array<{ organization_id: number; name: string; city: string; capability: string }>;
}

export default function MatchesPage() {
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [matches, setMatches] = useState<MatchResultItem[]>([]);
  const [rescue, setRescue] = useState<RescueReport | null>(null);

  async function loadMatches(incCode: string) {
    const res = await apiFetch<{ matches: MatchResultItem[]; zero_match_rescue: RescueReport }>(`/api/requests/${incCode}/matches`);
    setMatches(res.matches);
    setRescue(res.zero_match_rescue);
  }

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => {
      setIncidents(r.items);
      const def = r.items.find((i) => i.incident_code === "SL-001")?.incident_code || r.items[0]?.incident_code;
      if (def) {
        setCode(def);
        loadMatches(def);
      }
    });
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <CheckCircle2 className="w-6 h-6 text-emerald-400" />
              Match Results & Zero-Match Rescue Mode
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Privacy-preserving discovery showing only verified shareable quantities, compatibility status, and explicit rejection reasons.
            </p>
          </div>
          <select
            value={code}
            onChange={(e) => {
              setCode(e.target.value);
              loadMatches(e.target.value);
            }}
            className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
          >
            {incidents.map((i) => <option key={i.id} value={i.incident_code}>{i.incident_code} — {i.title}</option>)}
          </select>
        </div>

        <div className="cmd-card p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-[#1E304F]">
              <tr>
                <th className="py-2 pr-4">Supplier / Factory</th>
                <th className="py-2 pr-4">Part</th>
                <th className="py-2 pr-4">Compatibility</th>
                <th className="py-2 pr-4">Safe-to-Share Qty</th>
                <th className="py-2 pr-4">ETA / Distance</th>
                <th className="py-2 pr-4">Unit Price</th>
                <th className="py-2">Notes / Rejection Reasons</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E304F]/60">
              {matches.map((m) => (
                <tr key={m.id}>
                  <td className="py-2.5 pr-4 font-medium">{m.supplier_name}</td>
                  <td className="py-2.5 pr-4 font-mono">{m.part_number}</td>
                  <td className="py-2.5 pr-4">
                    <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${STATUS_COLORS[m.compatibility_status] || ""}`}>
                      {m.compatibility_status}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 font-bold">{m.safe_to_share_qty}</td>
                  <td className="py-2.5 pr-4">{m.estimated_delivery_minutes}m · {m.distance_km}km</td>
                  <td className="py-2.5 pr-4">{formatINR(m.unit_price)}</td>
                  <td className="py-2.5 text-slate-400">
                    {!m.confirmation_valid ? (
                      <span className="text-red-400 inline-flex items-center gap-1"><XCircle className="w-3.5 h-3.5" /> Confirmation expired</span>
                    ) : m.rejection_reasons.length > 0 ? (
                      <span className="text-amber-300 inline-flex items-center gap-1"><AlertCircle className="w-3.5 h-3.5 shrink-0" /> {m.rejection_reasons[0]}</span>
                    ) : (
                      <span className="text-emerald-400">Verified compatible & active</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {rescue && (
          <div className="cmd-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold flex items-center gap-2">
                <LifeBuoy className="w-4 h-4 text-amber-400" />
                Zero-Match Rescue Mode & Workshop Escalation ({rescue.overall_status})
              </h2>
            </div>
            <p className="text-xs text-slate-400">{rescue.safety_notice}</p>
            <div className="grid sm:grid-cols-2 gap-3">
              {rescue.repair_and_manufacturing_workshops.map((w) => (
                <div key={w.organization_id} className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F] text-xs flex items-start gap-2.5">
                  <Wrench className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold text-white">{w.name}</div>
                    <div className="text-slate-400">{w.city} · {w.capability}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
