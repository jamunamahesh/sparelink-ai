"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowRight, CheckCircle2, Play, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR, formatMinutes } from "@/lib/utils";
import type { IncidentItem, RecoveryPlan } from "@/types";

export default function RecoveryPlansPage() {
  const { pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [plans, setPlans] = useState<RecoveryPlan[]>([]);
  const [optimizing, setOptimizing] = useState(false);

  async function loadPlans(incCode: string) {
    const res = await apiFetch<{ plans: RecoveryPlan[] }>(`/api/requests/${incCode}/plans`);
    setPlans(res.plans);
  }

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => {
      setIncidents(r.items);
      const def = r.items.find((i) => i.incident_code === "SL-001")?.incident_code || r.items[0]?.incident_code;
      if (def) {
        setCode(def);
        loadPlans(def);
      }
    });
  }, []);

  async function runOptimize() {
    setOptimizing(true);
    try {
      const res = await apiFetch<{ plans: RecoveryPlan[] }>(`/api/requests/${code}/optimize`, { method: "POST" });
      setPlans(res.plans);
      pushToast({ title: "Optimizer Complete", description: `Generated ${res.plans.length} strategies for ${code}`, variant: "success" });
    } catch (err) {
      pushToast({ title: "Optimization Failed", description: (err as Error).message, variant: "error" });
    } finally {
      setOptimizing(false);
    }
  }

  async function selectPlan(planId: number) {
    const reason = prompt("Record reason for selecting this recovery plan:", "Preferred operational balance") || "Operator selected";
    try {
      await apiFetch(`/api/plans/${planId}/select`, { method: "POST", body: JSON.stringify({ reason }) });
      await loadPlans(code);
      pushToast({ title: "Active Plan Updated", variant: "success" });
    } catch (err) {
      pushToast({ title: "Selection Rejected", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Activity className="w-6 h-6 text-blue-400" />
              Downtime-Aware Recovery Plan Comparison
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Compares split sourcing, mutual-aid borrowing, single-supplier, and equivalent fallback minimizing total downtime + direct cost.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <select
              value={code}
              onChange={(e) => {
                setCode(e.target.value);
                loadPlans(e.target.value);
              }}
              className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
            >
              {incidents.map((i) => <option key={i.id} value={i.incident_code}>{i.incident_code} — {i.title}</option>)}
            </select>
            <button
              onClick={runOptimize}
              disabled={optimizing}
              className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Play className="w-3.5 h-3.5" />
              {optimizing ? "Solving..." : "Re-Run Optimizer"}
            </button>
          </div>
        </div>

        <div className="grid lg:grid-cols-2 gap-5">
          {plans.map((p) => (
            <div
              key={p.id}
              className={`cmd-card p-5 space-y-4 ${p.is_recommended ? "ring-2 ring-blue-500" : ""}`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold text-blue-400">{p.plan_code}</span>
                    {p.is_recommended && (
                      <span className="px-2 py-0.5 rounded bg-blue-600 text-white text-[10px] font-bold">RECOMMENDED</span>
                    )}
                    <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${p.status === "SUPERSEDED" ? "bg-slate-700 text-slate-300" : "bg-emerald-500/20 text-emerald-300"}`}>
                      {p.status}
                    </span>
                  </div>
                  <h2 className="text-base font-bold mt-1">{p.plan_name}</h2>
                </div>
                <span className={`px-2 py-1 rounded text-[10px] font-bold flex items-center gap-1 ${
                  p.risk_level === "LOW" ? "bg-emerald-500/20 text-emerald-300" : p.risk_level === "MODERATE" ? "bg-amber-500/20 text-amber-300" : "bg-red-500/20 text-red-300"
                }`}>
                  <ShieldAlert className="w-3 h-3" /> {p.risk_level} RISK
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Restart ETA</div>
                  <div className="font-bold text-emerald-400">{formatMinutes(p.expected_restart_minutes)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Downtime Loss</div>
                  <div className="font-bold text-white">{formatINR(p.projected_downtime_loss)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Total Cost</div>
                  <div className="font-bold text-blue-400">{formatINR(p.total_recovery_cost)}</div>
                </div>
              </div>

              <div className="space-y-1.5 text-xs">
                <div className="text-slate-400 font-semibold">Supplier Allocations ({p.total_allocated_qty} units)</div>
                {p.allocations.map((a) => (
                  <div key={a.id} className="flex items-center justify-between px-2.5 py-1.5 rounded bg-[#0B1220] border border-[#1E304F]">
                    <span>{a.supplier_name}</span>
                    <span className="font-mono">
                      {a.allocated_qty} units · {a.delivery_minutes}m · {formatINR(a.unit_price)}/u
                    </span>
                  </div>
                ))}
              </div>

              <p className="text-xs text-slate-400 leading-relaxed">{p.explanation}</p>

              <div className="flex items-center justify-between pt-2 border-t border-[#1E304F] text-xs">
                <span className="text-emerald-400 font-semibold">
                  Gross Savings: {formatINR(p.potential_gross_savings)}
                </span>
                <div className="flex items-center gap-2">
                  {!p.is_recommended && p.is_feasible && p.status !== "SUPERSEDED" && (
                    <button onClick={() => selectPlan(p.id)} className="px-3 py-1.5 rounded border border-blue-500/40 text-blue-400 hover:bg-blue-500/10 font-medium">
                      Select Plan
                    </button>
                  )}
                  <Link href="/approvals" className="px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold inline-flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
