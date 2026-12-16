"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Lock, Shield, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import type { IncidentItem, RecoveryPlan } from "@/types";

export default function ApprovalsPage() {
  const { user, pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [plans, setPlans] = useState<RecoveryPlan[]>([]);
  const [busy, setBusy] = useState(false);

  async function load(incCode: string) {
    const res = await apiFetch<{ plans: RecoveryPlan[] }>(`/api/requests/${incCode}/plans`);
    setPlans(res.plans);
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

  async function submitTech(planId: number, decision: "APPROVED" | "REJECTED") {
    setBusy(true);
    try {
      await apiFetch(`/api/plans/${planId}/technical-approval`, {
        method: "POST",
        body: JSON.stringify({ decision, notes: `Technical ${decision} by ${user?.full_name}` }),
      });
      await load(code);
      pushToast({ title: `Technical ${decision}`, variant: "success" });
    } catch (err) {
      pushToast({ title: "Technical Approval Denied", description: (err as Error).message, variant: "error" });
    } finally {
      setBusy(false);
    }
  }

  async function submitProc(planId: number, decision: "APPROVED" | "REJECTED") {
    setBusy(true);
    try {
      await apiFetch(`/api/plans/${planId}/procurement-approval`, {
        method: "POST",
        body: JSON.stringify({ decision, notes: `Procurement ${decision} by ${user?.full_name}` }),
      });
      await load(code);
      pushToast({ title: `Procurement ${decision}`, variant: "success" });
    } catch (err) {
      pushToast({ title: "Procurement Approval Denied", description: (err as Error).message, variant: "error" });
    } finally {
      setBusy(false);
    }
  }

  async function handleReserve(planId: number, planCode: string) {
    setBusy(true);
    try {
      const res = await apiFetch<{ reservations: Array<{ reservation_code: string }> }>(`/api/plans/${planId}/reserve`, {
        method: "POST",
        body: JSON.stringify({ idempotency_key: `ui-res-${planCode}-${planId}` }),
      });
      await load(code);
      pushToast({
        title: "Atomic Reservation Committed",
        description: `Committed ${res.reservations.length} stock reservations & generated simulated dispatch orders.`,
        variant: "success",
      });
    } catch (err) {
      pushToast({ title: "Reservation Blocked", description: (err as Error).message, variant: "error" });
    } finally {
      setBusy(false);
    }
  }

  const activePlan = plans.find((p) => p.is_recommended) || plans[0];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Shield className="w-6 h-6 text-blue-400" />
              Human Approvals & Atomic Inventory Reservation
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Both Technical Engineering Approval and Procurement Approval are mandatory before atomic inventory reservation.
            </p>
          </div>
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
        </div>

        {activePlan && (
          <div className="cmd-card p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-mono text-xs text-blue-400">{activePlan.plan_code} · Status: {activePlan.status}</div>
                <h2 className="text-lg font-bold mt-0.5">{activePlan.plan_name}</h2>
              </div>
              <div className="text-right text-xs">
                <div className="text-slate-400">Direct Procurement + Freight</div>
                <div className="text-lg font-bold text-white">
                  {formatINR(activePlan.procurement_cost + activePlan.transport_cost)}
                </div>
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-4">
              {/* Technical Approval */}
              <div className="p-4 rounded-xl bg-[#0B1220] border border-[#1E304F] space-y-3">
                <div className="flex items-center justify-between">
                  <div className="font-semibold text-sm">1. Technical Compatibility Approval</div>
                  <span className={`text-xs font-bold ${activePlan.approvals.technical_approved ? "text-emerald-400" : "text-amber-400"}`}>
                    {activePlan.approvals.technical_decision}
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  Authorized role: <code className="text-blue-400">maintenance_engineer</code> (or admin). Switch roles in the top bar to test RBAC enforcement.
                </p>
                <div className="flex gap-2">
                  <button
                    disabled={busy}
                    onClick={() => submitTech(activePlan.id, "APPROVED")}
                    className="px-3 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve Technical
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => submitTech(activePlan.id, "REJECTED")}
                    className="px-3 py-2 rounded-lg border border-red-500/40 text-red-400 hover:bg-red-500/10 text-xs font-semibold flex items-center gap-1"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>

              {/* Procurement Approval */}
              <div className="p-4 rounded-xl bg-[#0B1220] border border-[#1E304F] space-y-3">
                <div className="flex items-center justify-between">
                  <div className="font-semibold text-sm">2. Procurement Financial Approval</div>
                  <span className={`text-xs font-bold ${activePlan.approvals.procurement_approved ? "text-emerald-400" : "text-amber-400"}`}>
                    {activePlan.approvals.procurement_decision}
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  Authorized role: <code className="text-blue-400">procurement_manager</code> (or admin). Validates prices & mutual-aid commitments.
                </p>
                <div className="flex gap-2">
                  <button
                    disabled={busy}
                    onClick={() => submitProc(activePlan.id, "APPROVED")}
                    className="px-3 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve Procurement
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => submitProc(activePlan.id, "REJECTED")}
                    className="px-3 py-2 rounded-lg border border-red-500/40 text-red-400 hover:bg-red-500/10 text-xs font-semibold flex items-center gap-1"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>
            </div>

            {/* Atomic Reservation */}
            <div className="p-4 rounded-xl bg-[#0B1220] border border-blue-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="text-xs space-y-1">
                <div className="font-semibold text-sm flex items-center gap-2">
                  <Lock className="w-4 h-4 text-blue-400" />
                  3. Atomic Idempotent Inventory Reservation
                </div>
                <div className="text-slate-400">
                  Transaction-safe conditional update guarantees zero negative stock and zero duplicate allocations.
                </div>
              </div>
              <button
                disabled={busy || activePlan.status === "RESERVED"}
                onClick={() => handleReserve(activePlan.id, activePlan.plan_code)}
                className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold shrink-0"
              >
                {activePlan.status === "RESERVED" ? "Already Reserved" : "Reserve Inventory Atomically"}
              </button>
            </div>

            {activePlan.reservations.length > 0 && (
              <div className="space-y-2 text-xs">
                <div className="font-semibold text-slate-300">Committed Reservations</div>
                <div className="grid sm:grid-cols-3 gap-2">
                  {activePlan.reservations.map((r) => (
                    <div key={r.id} className="p-3 rounded-lg bg-[#0B1220] border border-emerald-500/30">
                      <div className="font-mono text-emerald-400 font-bold">{r.reservation_code}</div>
                      <div className="text-white mt-0.5">{r.supplier_name}</div>
                      <div className="text-slate-400">{r.reserved_qty} units · {r.status}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
