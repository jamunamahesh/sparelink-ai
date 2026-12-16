"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Package,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { LiveDowntimeClock } from "@/components/LiveDowntimeClock";
import { apiFetch } from "@/lib/api";
import { STATUS_COLORS, formatINR, formatMinutes } from "@/lib/utils";
import type { IncidentItem, RecoveryPlan } from "@/types";

export default function DashboardPage() {
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [activePlans, setActivePlans] = useState<RecoveryPlan[]>([]);
  const [analytics, setAnalytics] = useState<Record<string, number> | null>(null);
  const [downtimeData, setDowntimeData] = useState<Array<{ incident_code: string; machine: string; downtime_minutes: number }>>([]);
  const [supplierData, setSupplierData] = useState<Array<{ supplier_name: string; reliability_score: number }>>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [incRes, anaRes, dtRes, supRes] = await Promise.all([
          apiFetch<{ items: IncidentItem[] }>("/api/requests"),
          apiFetch<Record<string, number>>("/api/analytics"),
          apiFetch<{ by_machine: Array<{ incident_code: string; machine: string; downtime_minutes: number }> }>("/api/analytics/downtime"),
          apiFetch<{ suppliers: Array<{ supplier_name: string; reliability_score: number }> }>("/api/analytics/suppliers"),
        ]);
        setIncidents(incRes.items);
        setAnalytics(anaRes);
        setDowntimeData(dtRes.by_machine);
        setSupplierData(supRes.suppliers.slice(0, 6).map((s) => ({
          supplier_name: s.supplier_name.split(" — ")[0],
          reliability_score: Math.round(s.reliability_score * 100),
        })));

        const flagship = incRes.items.find((i) => i.incident_code === "SL-001") || incRes.items[0];
        if (flagship) {
          const pRes = await apiFetch<{ plans: RecoveryPlan[] }>(`/api/requests/${flagship.incident_code}/plans`);
          setActivePlans(pRes.plans);
        }
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const flagship = incidents.find((i) => i.incident_code === "SL-001") || incidents[0];
  const recommendedPlan = activePlans.find((p) => p.is_recommended) || activePlans[0];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Factory Emergency Command Center</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Real-time downtime telemetry, active recovery plans, and guided hackathon walkthrough.
            </p>
          </div>
          <div className="flex items-center gap-2.5">
            <Link
              href="/recovery-control"
              className="px-3.5 py-2 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-400 hover:bg-amber-500/20 text-xs font-semibold flex items-center gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Self-Healing Control
            </Link>
            <Link
              href="/sos"
              className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              Raise Emergency SOS
            </Link>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="cmd-card p-4">
            <div className="text-xs text-slate-400">Active Incidents</div>
            <div className="text-2xl font-bold mt-1">{loading ? "..." : analytics?.active_incidents ?? 0}</div>
            <div className="text-[11px] text-amber-400 mt-1">Persisted in database</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-xs text-slate-400">Resolved Incidents</div>
            <div className="text-2xl font-bold mt-1 text-emerald-400">{loading ? "..." : analytics?.resolved_incidents ?? 0}</div>
            <div className="text-[11px] text-slate-400 mt-1">Authorized restarts verified</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-xs text-slate-400">Projected Downtime Savings</div>
            <div className="text-2xl font-bold mt-1 text-blue-400">
              {loading ? "..." : formatINR(analytics?.estimated_downtime_savings_inr)}
            </div>
            <div className="text-[11px] text-slate-400 mt-1">Synthetic + active plan estimate</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-xs text-slate-400">Safety Stock Violations</div>
            <div className="text-2xl font-bold mt-1 text-emerald-400">
              {loading ? "..." : analytics?.safety_stock_constraint_violations ?? 0}
            </div>
            <div className="text-[11px] text-emerald-400 mt-1 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" /> Protected stock enforced
            </div>
          </div>
        </div>

        {/* Flagship Active Incident Card */}
        {flagship && (
          <div className="cmd-card p-5 border-l-4 border-l-red-500 space-y-4">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2.5 flex-wrap">
                  <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-red-500/20 text-red-300 border border-red-500/40">
                    {flagship.incident_code}
                  </span>
                  <span className={`text-[11px] font-semibold px-2 py-0.5 rounded border ${STATUS_COLORS[flagship.status] || "border-slate-600"}`}>
                    {flagship.status}
                  </span>
                  {flagship.is_synthetic && (
                    <span className="text-[10px] px-2 py-0.5 rounded bg-slate-700/60 text-slate-300">
                      SYNTHETIC DEMO
                    </span>
                  )}
                </div>
                <h2 className="text-lg font-bold mt-2">{flagship.title}</h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  {flagship.factory_name} · Required: {flagship.request?.required_quantity}× {flagship.request?.part_number} · Loss Rate: {formatINR(flagship.hourly_production_loss)}/hr
                </p>
              </div>
              <LiveDowntimeClock
                startedAt={flagship.breakdown_started_at}
                restartedAt={flagship.restarted_at}
                hourlyLoss={flagship.hourly_production_loss}
              />
            </div>

            {recommendedPlan && (
              <div className="grid md:grid-cols-4 gap-3 pt-2 border-t border-[#1E304F]/60 text-xs">
                <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Active Plan</div>
                  <div className="font-semibold text-white mt-0.5">{recommendedPlan.plan_code}</div>
                  <div className="text-[11px] text-blue-400">{recommendedPlan.strategy_type}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Projected Restart</div>
                  <div className="font-bold text-emerald-400 text-base mt-0.5">
                    {formatMinutes(recommendedPlan.expected_restart_minutes)}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {recommendedPlan.sourcing_completion_minutes}m sourcing + {recommendedPlan.installation_minutes}m install
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                  <div className="text-slate-400">Total Recovery Cost</div>
                  <div className="font-bold text-white text-base mt-0.5">{formatINR(recommendedPlan.total_recovery_cost)}</div>
                  <div className="text-[11px] text-emerald-400">Saves {formatINR(recommendedPlan.potential_gross_savings)}</div>
                </div>
                <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F] flex flex-col justify-between">
                  <div className="text-slate-400">Next Action</div>
                  <div className="flex flex-wrap gap-2 mt-1">
                    <Link href="/approvals" className="text-blue-400 hover:underline font-semibold inline-flex items-center gap-1">
                      Approvals & Reserve <ArrowRight className="w-3 h-3" />
                    </Link>
                    <Link href="/recovery-control" className="text-amber-400 hover:underline font-semibold inline-flex items-center gap-1">
                      Self-Healing <ArrowRight className="w-3 h-3" />
                    </Link>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Guided Demo Quick-Jump Strip */}
        <div className="cmd-card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-blue-400">
              Guided Demo Pipeline (SL-001 Flagship Walkthrough)
            </div>
            <span className="text-[11px] text-slate-400">Follow left-to-right or jump to any stage</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs">
            {[
              { label: "1. OCR & Identify", href: "/identification" },
              { label: "2. Digital DNA", href: "/digital-dna" },
              { label: "3. Split Plans", href: "/plans" },
              { label: "4. Approve & Reserve", href: "/approvals" },
              { label: "5. Simulate Cancel", href: "/recovery-control" },
              { label: "6. Deliver & Restart", href: "/deliveries" },
            ].map((step) => (
              <Link
                key={step.href}
                href={step.href}
                className="px-3 py-2 rounded-lg border border-[#1E304F] bg-[#0B1220] hover:border-blue-500/60 text-center font-medium transition-colors"
              >
                {step.label}
              </Link>
            ))}
          </div>
        </div>

        {/* Charts */}
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="cmd-card p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-blue-400" />
                Downtime by Machine / Incident (Minutes)
              </h3>
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={downtimeData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E304F" />
                  <XAxis dataKey="incident_code" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E304F", fontSize: 12 }} />
                  <Bar dataKey="downtime_minutes" fill="#2563EB" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="cmd-card p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                Supplier Reliability Score (%)
              </h3>
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={supplierData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E304F" />
                  <XAxis dataKey="supplier_name" stroke="#94a3b8" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
                  <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E304F", fontSize: 12 }} />
                  <Bar dataKey="reliability_score" fill="#22C55E" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* All Incidents List */}
        <div className="cmd-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Package className="w-4 h-4 text-amber-400" />
              All Recorded Incidents
            </h3>
            <Link href="/incidents" className="text-xs text-blue-400 hover:underline">View Full History</Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1E304F]">
                <tr>
                  <th className="py-2 pr-4">Code</th>
                  <th className="py-2 pr-4">Title</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Part & Qty</th>
                  <th className="py-2 pr-4">Hourly Loss</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E304F]/60">
                {incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td className="py-2.5 pr-4 font-mono font-bold text-blue-400">{inc.incident_code}</td>
                    <td className="py-2.5 pr-4">{inc.title}</td>
                    <td className="py-2.5 pr-4">
                      <span className={`px-2 py-0.5 rounded border text-[10px] font-semibold ${STATUS_COLORS[inc.status] || ""}`}>
                        {inc.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 font-mono">
                      {inc.request?.required_quantity}× {inc.request?.part_number || inc.request?.part_category}
                    </td>
                    <td className="py-2.5 pr-4">{formatINR(inc.hourly_production_loss)}/hr</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
