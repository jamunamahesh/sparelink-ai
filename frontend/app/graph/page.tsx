"use client";

import React, { useEffect, useState } from "react";
import ReactFlow, { Background, Controls, Edge, Node } from "reactflow";
import "reactflow/dist/style.css";
import { GitBranch, Network } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import type { IncidentItem } from "@/types";

interface GraphAPIResponse {
  incident_code: string;
  nodes: Array<{ id: string; node_type: string; label: string; properties: Record<string, unknown> }>;
  edges: Array<{ source: string; target: string; relation_type: string; properties: Record<string, unknown> }>;
  shortest_paths: Array<{ supplier_name: string; relation: string; delivery_minutes: number; available_qty: number }>;
  domino_effect: {
    failed_machine: { code: string; name: string };
    directly_affected_machines: Array<{ code: string; name: string }>;
    downstream_production_lines: Array<{ code: string; name: string; hourly_output_value: number }>;
    potential_delayed_customer_orders: number;
    estimated_non_double_counted_hourly_impact: number;
    recommended_priority: string;
  } | null;
}

export default function RecoveryGraphPage() {
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [code, setCode] = useState("SL-001");
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [graphData, setGraphData] = useState<GraphAPIResponse | null>(null);

  async function loadGraph(incCode: string) {
    const res = await apiFetch<GraphAPIResponse>(`/api/requests/${incCode}/graph`);
    setGraphData(res);

    const colX: Record<string, number> = {
      FACTORY_REQUESTING: 40,
      PRODUCTION_LINE: 40,
      MACHINE_FAILED: 260,
      SPARE_PART_REQUIRED: 500,
      SPARE_PART_CANDIDATE: 760,
      FACTORY_PARTNER: 1020,
      SUPPLIER: 1020,
      WORKSHOP: 1020,
    };
    const rowCounters: Record<number, number> = {};

    const rfNodes: Node[] = res.nodes.map((n) => {
      const x = colX[n.node_type] ?? 600;
      const idx = rowCounters[x] || 0;
      rowCounters[x] = idx + 1;
      const color =
        n.node_type === "MACHINE_FAILED"
          ? "#EF4444"
          : n.node_type === "FACTORY_REQUESTING"
          ? "#2563EB"
          : n.node_type === "FACTORY_PARTNER" || n.node_type === "SUPPLIER"
          ? "#22C55E"
          : "#F59E0B";
      return {
        id: n.id,
        position: { x, y: 40 + idx * 95 },
        data: { label: `${n.label}` },
        style: {
          background: "#111C2E",
          color: "#F8FAFC",
          border: `1.5px solid ${color}`,
          borderRadius: 10,
          fontSize: 11,
          padding: "8px 10px",
          width: 200,
        },
      };
    });

    const rfEdges: Edge[] = res.edges.map((e, i) => ({
      id: `e-${i}`,
      source: e.source,
      target: e.target,
      label: e.relation_type,
      animated: e.relation_type.startsWith("CAN_"),
      style: { stroke: e.relation_type === "VERIFIED_COMPATIBLE" ? "#22C55E" : "#3B82F6" },
      labelStyle: { fill: "#94A3B8", fontSize: 9 },
    }));

    setNodes(rfNodes);
    setEdges(rfEdges);
  }

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => {
      setIncidents(r.items);
      const def = r.items.find((i) => i.incident_code === "SL-001")?.incident_code || r.items[0]?.incident_code;
      if (def) {
        setCode(def);
        loadGraph(def);
      }
    });
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <GitBranch className="w-6 h-6 text-blue-400" />
              Industrial Emergency Recovery Graph & Domino Analysis
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              NetworkX graph traversal modeled in React Flow, plus downstream machine dependency impact.
            </p>
          </div>
          <select
            value={code}
            onChange={(e) => {
              setCode(e.target.value);
              loadGraph(e.target.value);
            }}
            className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
          >
            {incidents.map((i) => <option key={i.id} value={i.incident_code}>{i.incident_code} — {i.title}</option>)}
          </select>
        </div>

        <div className="cmd-card h-[460px] overflow-hidden">
          <ReactFlow nodes={nodes} edges={edges} fitView>
            <Background color="#1E304F" gap={18} />
            <Controls />
          </ReactFlow>
        </div>

        <div className="grid lg:grid-cols-2 gap-5">
          <div className="cmd-card p-5 space-y-3 text-xs">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <Network className="w-4 h-4 text-emerald-400" />
              Shortest Recovery Pathways (Time-Ranked)
            </h2>
            <div className="space-y-2">
              {graphData?.shortest_paths.map((sp, i) => (
                <div key={i} className="flex items-center justify-between p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                  <span className="font-medium text-white">{sp.supplier_name}</span>
                  <span className="font-mono text-emerald-400">
                    {sp.relation} · {sp.delivery_minutes}m · {sp.available_qty}u
                  </span>
                </div>
              ))}
            </div>
          </div>

          {graphData?.domino_effect && (
            <div className="cmd-card p-5 space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold">Industrial Domino Effect Analysis (Synthetic DAG)</h2>
                <span className="px-2 py-0.5 rounded bg-red-500/20 text-red-300 font-bold">
                  {graphData.domino_effect.recommended_priority} PRIORITY
                </span>
              </div>
              <div className="p-3 rounded bg-[#0B1220] border border-[#1E304F] space-y-1.5">
                <div>Failed Root Machine: <strong>{graphData.domino_effect.failed_machine.name}</strong></div>
                <div>
                  Affected Downstream Machines:{" "}
                  {graphData.domino_effect.directly_affected_machines.map((m) => m.name).join(", ") || "None"}
                </div>
                <div>
                  Downstream Production Lines:{" "}
                  {graphData.domino_effect.downstream_production_lines.map((l) => l.name).join(", ") || "None"}
                </div>
                <div>Potential Customer Orders at Risk: <strong>{graphData.domino_effect.potential_delayed_customer_orders}</strong></div>
                <div>
                  Non-Double-Counted Hourly Impact:{" "}
                  <strong className="text-amber-400">
                    {formatINR(graphData.domino_effect.estimated_non_double_counted_hourly_impact)}/hr
                  </strong>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
