"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, ArrowRight, CheckCircle2, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR, formatMinutes } from "@/lib/utils";
import type { IncidentItem, RecoveryPlan } from "@/types";

interface ReplanHistory {
  id: number;
  version_number: number;
  trigger_event: string;
  reason: string;
  diff_summary: Record<string, unknown>;
  created_at: string;
}

export default function RecoveryControlCenterPage() {
  const { pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [plans, setPlans] = useState<RecoveryPlan[]>([]);
  const [history, setHistory] = useState<ReplanHistory[]>([]);
  const [simulating, setSimulating] = useState(false);

  async function load(incCode: string) {
    const res = await apiFetch<{ plans: RecoveryPlan[]; replanning_history: ReplanHistory[] }>(`/api/requests/${incCode}/plans`);
    setPlans(res.plans);
    setHistory(res.replanning_history);
  }

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => {
      setIncidents(r.items);
      const def = r.items.find((i) => i.incident_code === "SL-001")?.incident_code || r.items[0]?.incident_code;
      if (def) {
        setCode(def);
        load(def);
      }
    });
  }, []);

  async function handleSimulateCancellation() {
    setSimulating(true);
    try {
      const res = await apiFetch<{ cancelled_supplier: string; revised_plan: RecoveryPlan }>(
        `/api/requests/${code}/simulate-supplier-cancellation`,
        {
          method: "POST",
          body: JSON.stringify({
            reason: "Demo Trigger: Supplier D stock damaged before dispatch",
            cancellation_elapsed_minutes: 0,
          }),
        }
      );
      await load(code);
      pushToast({
        title: "Self-Healing Replan Executed",
        description: `${res.cancelled_supplier} cancelled. Generated ${res.revised_plan.plan_code} preserving valid allocations.`,
        variant: "warning",
      });
    } catch (err) {
      pushToast({ title: "Simulation Error", description: (err as Error).message, variant: "error" });
    } finally {
      setSimulating(false);
    }
  }

  const currentPlan = plans.find((p) => p.is_recommended) || plans[0];
  const originalPlan = plans.find((p) => p.version_number === 1) || plans[plans.length - 1];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <RefreshCw className="w-6 h-6 text-amber-400" />
              Self-Healing Recovery Control Center
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Preserves unaffected reservations, invalidates failed allocations, and re-runs OR-Tools split-sourcing optimization live.
            </p>
          </div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <select
              value={code}
              onChange={(e) => {
                setCode(e.target.value);
                load(e.target.value);
              }}
              className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
            >
              {incidents.map((i) => <option key={i.id} value={i.incident_code}>{i.incident_code} — {i.title}</option>)}
            </select>
            <button
              onClick={handleSimulateCancellation}
              disabled={simulating}
              className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-bold flex items-center gap-1.5 shadow"
            >
              <AlertTriangle className="w-4 h-4" />
              {simulating ? "Replanning..." : "Demo: Simulate Supplier D Cancellation"}
            </button>
          </div>
        </div>

        {/* Before vs Current Comparison */}
        <div className="grid lg:grid-cols-2 gap-5">
          {originalPlan && (
            <div className="cmd-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-slate-400">Original Plan (v{originalPlan.version_number})</span>
                <span className="font-mono text-xs text-blue-400">{originalPlan.plan_code}</span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Restart ETA</div>
                  <div className="font-bold text-white">{formatMinutes(originalPlan.expected_restart_minutes)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Downtime Loss</div>
                  <div className="font-bold text-white">{formatINR(originalPlan.projected_downtime_loss)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Gross Savings</div>
                  <div className="font-bold text-emerald-400">{formatINR(originalPlan.potential_gross_savings)}</div>
                </div>
              </div>
              <div className="space-y-1.5 text-xs">
                {originalPlan.allocations.map((a) => (
                  <div key={a.id} className="flex items-center justify-between p-2 rounded bg-[#0B1220] border border-[#1E304F]">
                    <span className="flex items-center gap-1.5">
                      {a.allocation_status === "CANCELLED" ? (
                        <XCircle className="w-3.5 h-3.5 text-red-400" />
                      ) : (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      )}
                      {a.supplier_name}
                    </span>
                    <span className="font-mono">
                      {a.allocated_qty}u · {a.delivery_minutes}m · {a.allocation_status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {currentPlan && (
            <div className="cmd-card p-5 space-y-3 ring-2 ring-amber-500/60">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-amber-400">
                  Current Active Recovery Plan (v{currentPlan.version_number})
                </span>
                <span className="font-mono text-xs text-white">{currentPlan.plan_code}</span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Restart ETA</div>
                  <div className="font-bold text-emerald-400">{formatMinutes(currentPlan.expected_restart_minutes)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Downtime Loss</div>
                  <div className="font-bold text-amber-400">{formatINR(currentPlan.projected_downtime_loss)}</div>
                </div>
                <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Gross Savings</div>
                  <div className="font-bold text-emerald-400">{formatINR(currentPlan.potential_gross_savings)}</div>
                </div>
              </div>
              <div className="space-y-1.5 text-xs">
                {currentPlan.allocations.map((a) => (
                  <div key={a.id} className="flex items-center justify-between p-2 rounded bg-[#0B1220] border border-[#1E304F]">
                    <span className="flex items-center gap-1.5">
                      <ShieldCheck className={`w-3.5 h-3.5 ${a.allocation_status === "PRESERVED" ? "text-emerald-400" : "text-blue-400"}`} />
                      {a.supplier_name}
                    </span>
                    <span className="font-mono">
                      {a.allocated_qty}u · {a.delivery_minutes}m ·{" "}
                      <strong className={a.allocation_status === "PRESERVED" ? "text-emerald-400" : "text-blue-400"}>
                        {a.allocation_status}
                      </strong>
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-[#1E304F] text-xs">
                <span>
                  Approvals: Tech ({currentPlan.approvals.technical_decision}) · Proc ({currentPlan.approvals.procurement_decision})
                </span>
                <Link href="/approvals" className="text-blue-400 hover:underline font-semibold inline-flex items-center gap-1">
                  Approve & Reserve Replacement <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Replanning History */}
        <div className="cmd-card p-5 space-y-3">
          <h2 className="text-sm font-bold">Replanning Audit & Diff History</h2>
          {history.length === 0 ? (
            <p className="text-xs text-slate-400">
              No replanning events triggered yet for {code}. Click &ldquo;Demo: Simulate Supplier D Cancellation&rdquo; to execute live self-healing replanning.
            </p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {history.map((h) => (
                <div key={h.id} className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F] space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-amber-400">v{h.version_number} · {h.trigger_event}</span>
                    <span className="text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
                  </div>
                  <p className="text-slate-300">{h.reason}</p>
                  <pre className="text-[11px] font-mono text-slate-400">{JSON.stringify(h.diff_summary)}</pre>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
