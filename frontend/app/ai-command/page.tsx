"use client";

import React, { useEffect, useState } from "react";
import { Bot, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import type { IncidentItem } from "@/types";

interface AgentExec {
  id: number;
  agent_name: string;
  task_name: string;
  status: string;
  method: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  duration_ms: number;
  error_message: string | null;
  requires_manual_review: boolean;
  started_at: string;
}

export default function AICommandCenterPage() {
  const { pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [executions, setExecutions] = useState<AgentExec[]>([]);

  async function load(incCode: string) {
    const res = await apiFetch<{ executions: AgentExec[] }>(`/api/requests/${incCode}/agents`);
    setExecutions(res.executions);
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

  async function retryTask(id: number) {
    await apiFetch(`/api/agents/${id}/retry`, { method: "POST" });
    await load(code);
    pushToast({ title: "Agent Execution Retried", variant: "success" });
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Bot className="w-6 h-6 text-blue-400" />
              Six-Agent AI Command Center
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Real persisted execution logs from Identification, Discovery, Compatibility, Trust, Logistics, and Optimization agents.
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

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {executions.map((ex) => (
            <div key={ex.id} className="cmd-card p-4 space-y-3 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-bold text-sm text-white">{ex.agent_name}</div>
                  <div className="text-slate-400 mt-0.5">{ex.task_name}</div>
                </div>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  ex.status === "COMPLETED" ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"
                }`}>
                  {ex.status}
                </span>
              </div>

              <div className="flex items-center justify-between text-[11px]">
                <span className="px-2 py-0.5 rounded bg-blue-500/15 text-blue-300 font-mono">{ex.method}</span>
                <span className="text-slate-400">{ex.duration_ms} ms</span>
              </div>

              <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                <div className="text-[10px] uppercase text-slate-400 mb-1">Input</div>
                <pre className="text-[10px] font-mono text-slate-300 overflow-x-auto">{JSON.stringify(ex.input_summary, null, 2)}</pre>
              </div>
              <div className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                <div className="text-[10px] uppercase text-slate-400 mb-1">Output</div>
                <pre className="text-[10px] font-mono text-emerald-300 overflow-x-auto">{JSON.stringify(ex.output_summary, null, 2)}</pre>
              </div>

              <div className="flex items-center justify-between pt-1">
                {ex.requires_manual_review ? (
                  <span className="text-amber-400 font-semibold">Human approval required</span>
                ) : (
                  <span className="text-slate-400">Automated step complete</span>
                )}
                {ex.status !== "COMPLETED" && (
                  <button onClick={() => retryTask(ex.id)} className="inline-flex items-center gap-1 text-blue-400 hover:underline">
                    <RefreshCw className="w-3 h-3" /> Retry
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
