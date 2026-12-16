"use client";

import React, { useEffect, useState } from "react";
import { Play, Sliders } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR, formatMinutes } from "@/lib/utils";
import type { IncidentItem, RecoveryPlan } from "@/types";

interface SimulationOutput {
  is_simulation: boolean;
  mutates_database: boolean;
  simulated_plan: {
    feasible: boolean;
    solver_used: string;
    total_allocated_qty: number;
    shortage_qty: number;
    expected_restart_minutes: number;
    direct_cost: number;
    projected_downtime_loss: number;
    total_recovery_cost: number;
    potential_gross_savings: number;
    potential_net_savings: number;
    explanation: string;
    allocations: Array<{ supplier_name: string; allocated_qty: number; delivery_minutes: number; unit_price: number }>;
  };
  before_plan: {
    plan_code: string;
    expected_restart_minutes: number;
    projected_downtime_loss: number;
    total_recovery_cost: number;
    potential_gross_savings: number;
  } | null;
}

export default function SimulatorPage() {
  const { pushToast } = useApp();
  const [plans, setPlans] = useState<RecoveryPlan[]>([]);
  const [basePlanId, setBasePlanId] = useState<number>(0);
  const [hourlyLoss, setHourlyLoss] = useState(50000);
  const [requiredQty, setRequiredQty] = useState(10);
  const [priceMult, setPriceMult] = useState(1.0);
  const [deliveryDelta, setDeliveryDelta] = useState(0);
  const [safetyDelta, setSafetyDelta] = useState(0);
  const [result, setResult] = useState<SimulationOutput | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then(async (r) => {
      const target = r.items.find((i) => i.incident_code === "SL-001") || r.items[0];
      if (!target) return;
      const pRes = await apiFetch<{ plans: RecoveryPlan[] }>(`/api/requests/${target.incident_code}/plans`);
      setPlans(pRes.plans);
      const rec = pRes.plans.find((p) => p.is_recommended) || pRes.plans[0];
      if (rec) setBasePlanId(rec.id);
    });
  }, []);

  async function runSimulation(e: React.FormEvent) {
    e.preventDefault();
    if (!basePlanId) return;
    setRunning(true);
    try {
      const res = await apiFetch<SimulationOutput>(`/api/plans/${basePlanId}/simulate`, {
        method: "POST",
        body: JSON.stringify({
          hourly_production_loss: Number(hourlyLoss),
          required_quantity: Number(requiredQty),
          supplier_price_multiplier: Number(priceMult),
          delivery_duration_delta_minutes: Number(deliveryDelta),
          protected_safety_stock_delta: Number(safetyDelta),
        }),
      });
      setResult(res);
    } catch (err) {
      pushToast({ title: "Simulation Error", description: (err as Error).message, variant: "error" });
    } finally {
      setRunning(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Sliders className="w-6 h-6 text-blue-400" />
            Recovery What-If Simulator (Dry-Run Optimizer)
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Executes the real split-sourcing optimization engine under modified constraints without altering persisted incident records or reservations.
          </p>
        </div>

        <div className="grid lg:grid-cols-12 gap-5">
          <form onSubmit={runSimulation} className="lg:col-span-5 cmd-card p-5 space-y-4 text-xs">
            <div>
              <label className="text-slate-300 font-medium">Base Plan</label>
              <select value={basePlanId} onChange={(e) => setBasePlanId(Number(e.target.value))} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                {plans.map((p) => <option key={p.id} value={p.id}>{p.plan_code} — {p.plan_name}</option>)}
              </select>
            </div>
            <div>
              <label className="text-slate-300">Hourly Production Loss ({formatINR(hourlyLoss)}/hr)</label>
              <input type="range" min={10000} max={150000} step={5000} value={hourlyLoss} onChange={(e) => setHourlyLoss(Number(e.target.value))} className="w-full mt-1 accent-blue-500" />
            </div>
            <div>
              <label className="text-slate-300">Required Quantity ({requiredQty} units)</label>
              <input type="range" min={1} max={15} step={1} value={requiredQty} onChange={(e) => setRequiredQty(Number(e.target.value))} className="w-full mt-1 accent-blue-500" />
            </div>
            <div>
              <label className="text-slate-300">Supplier Price Multiplier ({priceMult.toFixed(2)}×)</label>
              <input type="range" min={0.5} max={2.5} step={0.1} value={priceMult} onChange={(e) => setPriceMult(Number(e.target.value))} className="w-full mt-1 accent-amber-500" />
            </div>
            <div>
              <label className="text-slate-300">Delivery Duration Delta ({deliveryDelta >= 0 ? `+${deliveryDelta}` : deliveryDelta} min)</label>
              <input type="range" min={-10} max={60} step={5} value={deliveryDelta} onChange={(e) => setDeliveryDelta(Number(e.target.value))} className="w-full mt-1 accent-amber-500" />
            </div>
            <div>
              <label className="text-slate-300">Extra Safety Stock Buffer ({safetyDelta} units)</label>
              <input type="range" min={0} max={3} step={1} value={safetyDelta} onChange={(e) => setSafetyDelta(Number(e.target.value))} className="w-full mt-1 accent-red-500" />
            </div>
            <button disabled={running} className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center justify-center gap-1.5">
              <Play className="w-4 h-4" /> {running ? "Running Optimizer..." : "Run What-If Simulation"}
            </button>
          </form>

          <div className="lg:col-span-7 space-y-4">
            {!result ? (
              <div className="cmd-card p-8 text-center text-xs text-slate-400">
                Adjust scenario sliders and click &ldquo;Run What-If Simulation&rdquo; to compare before-and-after optimization results.
              </div>
            ) : (
              <div className="cmd-card p-5 space-y-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-bold">
                    SIMULATION ONLY · DB UNMODIFIED
                  </span>
                  <span className="font-mono text-slate-400">Solver: {result.simulated_plan.solver_used}</span>
                </div>
                <div className="grid sm:grid-cols-3 gap-3">
                  <div className="p-3 rounded bg-[#0B1220] border border-[#1E304F]">
                    <div className="text-slate-400">Simulated Restart</div>
                    <div className="text-lg font-bold text-emerald-400">{formatMinutes(result.simulated_plan.expected_restart_minutes)}</div>
                    {result.before_plan && <div className="text-[11px] text-slate-400">Baseline: {formatMinutes(result.before_plan.expected_restart_minutes)}</div>}
                  </div>
                  <div className="p-3 rounded bg-[#0B1220] border border-[#1E304F]">
                    <div className="text-slate-400">Total Recovery Cost</div>
                    <div className="text-lg font-bold text-white">{formatINR(result.simulated_plan.total_recovery_cost)}</div>
                    {result.before_plan && <div className="text-[11px] text-slate-400">Baseline: {formatINR(result.before_plan.total_recovery_cost)}</div>}
                  </div>
                  <div className="p-3 rounded bg-[#0B1220] border border-[#1E304F]">
                    <div className="text-slate-400">Net Savings</div>
                    <div className="text-lg font-bold text-blue-400">{formatINR(result.simulated_plan.potential_net_savings)}</div>
                    <div className="text-[11px] text-slate-400">Allocated: {result.simulated_plan.total_allocated_qty}u</div>
                  </div>
                </div>
                <p className="text-slate-300">{result.simulated_plan.explanation}</p>
                <div className="space-y-1.5">
                  {result.simulated_plan.allocations.map((a, idx) => (
                    <div key={idx} className="flex justify-between p-2 rounded bg-[#0B1220] border border-[#1E304F]">
                      <span>{a.supplier_name}</span>
                      <span className="font-mono">{a.allocated_qty}u · {a.delivery_minutes}m · {formatINR(a.unit_price)}/u</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
