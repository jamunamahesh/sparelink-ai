"use client";

import React, { useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";

interface PredictionRow {
  part_number: string;
  part_name: string;
  avg_monthly_consumption: number;
  current_network_physical_stock: number;
  suggested_safety_stock: number;
  recommended_reorder_qty: number;
  shortage_warning: boolean;
  is_synthetic_forecast: boolean;
}

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState<Record<string, unknown>>({});
  const [predictions, setPredictions] = useState<PredictionRow[]>([]);
  const [suppliers, setSuppliers] = useState<Array<{ supplier_name: string; reliability_score: number; on_time_deliveries: number; total_orders: number }>>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<Record<string, unknown>>("/api/analytics"),
      apiFetch<{ predictions: PredictionRow[] }>("/api/analytics/predictions"),
      apiFetch<{ suppliers: Array<{ supplier_name: string; reliability_score: number; on_time_deliveries: number; total_orders: number }> }>("/api/analytics/suppliers"),
    ]).then(([a, p, s]) => {
      setAnalytics(a);
      setPredictions(p.predictions);
      setSuppliers(s.suppliers);
    });
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-blue-400" />
            Industrial Impact & Predictive Inventory Analytics
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Metrics derived from actual database records. Seeded baseline predictions are explicitly labeled synthetic.
          </p>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div className="cmd-card p-4">
            <div className="text-slate-400">Total Incidents</div>
            <div className="text-2xl font-bold mt-1">{String(analytics.total_incidents ?? 0)}</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-slate-400">Replanning Success Rate</div>
            <div className="text-2xl font-bold mt-1 text-emerald-400">{String(analytics.replanning_success_rate_pct ?? 0)}%</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-slate-400">Dormant Inventory Flagged</div>
            <div className="text-2xl font-bold mt-1 text-amber-400">{String(analytics.dormant_inventory_items ?? 0)}</div>
          </div>
          <div className="cmd-card p-4">
            <div className="text-slate-400">Estimated Downtime Savings</div>
            <div className="text-2xl font-bold mt-1 text-blue-400">{formatINR(Number(analytics.estimated_downtime_savings_inr ?? 0))}</div>
          </div>
        </div>

        <div className="cmd-card p-5">
          <h2 className="text-sm font-bold mb-3">Supplier Reliability & Feedback Metrics</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={suppliers.map((s) => ({ name: s.supplier_name.split(" — ")[0], score: Math.round(s.reliability_score * 100) }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E304F" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E304F", fontSize: 12 }} />
                <Bar dataKey="score" fill="#2563EB" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="cmd-card p-5 overflow-x-auto text-xs">
          <h2 className="text-sm font-bold mb-3">Predictive Inventory Intelligence (Moving-Average Baseline)</h2>
          <table className="w-full text-left">
            <thead className="text-slate-400 border-b border-[#1E304F]">
              <tr>
                <th className="py-2 pr-4">Part</th>
                <th className="py-2 pr-4">Avg Monthly Use</th>
                <th className="py-2 pr-4">Network Stock</th>
                <th className="py-2 pr-4">Suggested Safety Stock</th>
                <th className="py-2 pr-4">Reorder Recommendation</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E304F]/60">
              {predictions.map((p) => (
                <tr key={p.part_number}>
                  <td className="py-2.5 pr-4 font-mono font-bold">{p.part_number}</td>
                  <td className="py-2.5 pr-4">{p.avg_monthly_consumption}</td>
                  <td className="py-2.5 pr-4">{p.current_network_physical_stock}</td>
                  <td className="py-2.5 pr-4">{p.suggested_safety_stock}</td>
                  <td className="py-2.5 pr-4">{p.recommended_reorder_qty} units</td>
                  <td className="py-2.5">
                    {p.shortage_warning ? (
                      <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-semibold">SHORTAGE RISK (SYNTHETIC)</span>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-semibold">HEALTHY</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
