"use client";

import React, { useEffect, useState } from "react";
import { Download, Network, Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch, getApiBaseUrl, getToken } from "@/lib/api";
import { formatINR } from "@/lib/utils";

interface BenchmarkSummaryRow {
  algorithm: string;
  fulfillment_success_rate_pct: number;
  avg_recovery_time_minutes: number | null;
  avg_total_recovery_cost: number | null;
  safety_stock_violations: number;
  incomplete_allocations: number;
  avg_execution_ms: number;
  post_cancellation_recovery_pct: number;
}

export default function BenchmarkPage() {
  const [summary, setSummary] = useState<BenchmarkSummaryRow[]>([]);
  const [note, setNote] = useState("");
  const [running, setRunning] = useState(false);

  async function runSuite() {
    setRunning(true);
    try {
      const res = await apiFetch<{ summary: BenchmarkSummaryRow[]; note: string }>("/api/benchmark/run", { method: "POST" });
      setSummary(res.summary);
      setNote(res.note);
    } finally {
      setRunning(false);
    }
  }

  useEffect(() => {
    runSuite();
  }, []);

  async function downloadCSV() {
    const base = getApiBaseUrl();
    const resp = await fetch(`${base}/api/benchmark/results?format=csv`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    const text = await resp.text();
    const blob = new Blob([text], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "sparelink_benchmark_results.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Network className="w-6 h-6 text-blue-400" />
              Algorithm Benchmarking Suite
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Live execution comparing 5 sourcing algorithms across identical synthetic incidents and supplier cancellation shocks.
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={runSuite} disabled={running} className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold inline-flex items-center gap-1.5">
              <Play className="w-3.5 h-3.5" /> {running ? "Running..." : "Re-Run Benchmark"}
            </button>
            <button onClick={downloadCSV} className="px-3.5 py-2 rounded-lg border border-[#1E304F] bg-[#111C2E] text-xs font-semibold inline-flex items-center gap-1.5">
              <Download className="w-3.5 h-3.5" /> Download CSV
            </button>
          </div>
        </div>

        <div className="cmd-card p-5">
          <h2 className="text-sm font-bold mb-3">Fulfillment & Post-Cancellation Recovery Rate (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.map((s) => ({ name: s.algorithm.split(" ")[0], fulfillment: s.fulfillment_success_rate_pct, post_cancel: s.post_cancellation_recovery_pct }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E304F" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#0B1220", borderColor: "#1E304F", fontSize: 12 }} />
                <Bar dataKey="fulfillment" name="Fulfillment %" fill="#2563EB" radius={[4, 4, 0, 0]} />
                <Bar dataKey="post_cancel" name="Post-Cancel Recovery %" fill="#22C55E" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="cmd-card p-5 overflow-x-auto text-xs">
          <table className="w-full text-left">
            <thead className="text-slate-400 border-b border-[#1E304F]">
              <tr>
                <th className="py-2 pr-4">Algorithm</th>
                <th className="py-2 pr-4">Fulfillment %</th>
                <th className="py-2 pr-4">Post-Cancel %</th>
                <th className="py-2 pr-4">Avg Restart</th>
                <th className="py-2 pr-4">Avg Total Cost</th>
                <th className="py-2 pr-4">Shortages</th>
                <th className="py-2">Exec (ms)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E304F]/60">
              {summary.map((row) => (
                <tr key={row.algorithm}>
                  <td className="py-2.5 pr-4 font-semibold text-white">{row.algorithm}</td>
                  <td className="py-2.5 pr-4">{row.fulfillment_success_rate_pct}%</td>
                  <td className="py-2.5 pr-4 font-bold text-emerald-400">{row.post_cancellation_recovery_pct}%</td>
                  <td className="py-2.5 pr-4">{row.avg_recovery_time_minutes ? `${row.avg_recovery_time_minutes}m` : "—"}</td>
                  <td className="py-2.5 pr-4">{row.avg_total_recovery_cost ? formatINR(row.avg_total_recovery_cost) : "—"}</td>
                  <td className="py-2.5 pr-4">{row.incomplete_allocations}</td>
                  <td className="py-2.5 font-mono">{row.avg_execution_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {note && <p className="mt-3 text-[11px] text-slate-400">{note}</p>}
        </div>
      </div>
    </AppShell>
  );
}
