"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Fingerprint, HelpCircle, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { STATUS_COLORS } from "@/lib/utils";

interface PartRow {
  id: number;
  part_number: string;
  name: string;
  category: string;
  manufacturer: string;
  fingerprint_hash: string;
  completeness_score: number;
  verification_status: string;
}

interface DNADetail {
  part_id: number;
  part_number: string;
  name: string;
  canonical_json: Record<string, unknown>;
  fingerprint_hash: string;
  completeness_score: number;
  verification_status: string;
}

interface CompareResult {
  candidate_part_number: string;
  status: string;
  matching_specs: string[];
  mismatching_specs: string[];
  missing_specs: string[];
  rejection_reasons: string[];
  comparison_matrix: Record<string, { requested: unknown; candidate: unknown; status: string; note?: string }>;
  requires_engineering_approval: boolean;
}

export default function DigitalDNAPage() {
  const [parts, setParts] = useState<PartRow[]>([]);
  const [selectedPartId, setSelectedPartId] = useState<number>(1);
  const [dna, setDna] = useState<DNADetail | null>(null);
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null);

  async function inspectPart(partId: number) {
    setSelectedPartId(partId);
    const [d, c] = await Promise.all([
      apiFetch<DNADetail>(`/api/parts/${partId}/dna`),
      apiFetch<CompareResult>("/api/compatibility/compare", {
        method: "POST",
        body: JSON.stringify({
          requested_category: "bearing",
          requested_part_number: "6205-2RS",
          requested_specs: {
            bore_diameter_mm: 25.0,
            outer_diameter_mm: 52.0,
            width_mm: 15.0,
            seal_type: "2RS",
            dynamic_load_rating_kn: 14.0,
            max_rpm: 8000,
          },
          candidate_part_id: partId,
        }),
      }),
    ]);
    setDna(d);
    setCompareResult(c);
  }

  useEffect(() => {
    apiFetch<{ items: PartRow[] }>("/api/parts").then((res) => {
      setParts(res.items);
      if (res.items[0]) inspectPart(res.items[0].id);
    });
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Fingerprint className="w-6 h-6 text-blue-400" />
            Spare Part Digital DNA & Compatibility Matrix
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Canonical JSON technical fingerprints, SHA-256 verification hashes, and side-by-side constraint validation against SL-001 (6205-2RS).
          </p>
        </div>

        <div className="grid lg:grid-cols-12 gap-5">
          {/* Part Selector */}
          <div className="lg:col-span-4 cmd-card p-4 space-y-2 max-h-[600px] overflow-y-auto">
            <div className="text-xs font-semibold uppercase text-slate-400 mb-2">Catalog Components</div>
            {parts.map((p) => (
              <button
                key={p.id}
                onClick={() => inspectPart(p.id)}
                className={`w-full text-left p-3 rounded-lg border text-xs transition-colors ${
                  selectedPartId === p.id
                    ? "border-blue-500 bg-blue-500/10"
                    : "border-[#1E304F] bg-[#0B1220] hover:border-slate-500"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-white">{p.part_number}</span>
                  <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{p.category}</span>
                </div>
                <div className="text-slate-400 truncate mt-0.5">{p.name}</div>
                <div className="text-[10px] font-mono text-blue-400 mt-1 truncate">
                  SHA256: {p.fingerprint_hash?.slice(0, 20)}...
                </div>
              </button>
            ))}
          </div>

          {/* Side-by-side Comparison + Canonical JSON */}
          <div className="lg:col-span-8 space-y-5">
            {compareResult && (
              <div className="cmd-card p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-xs text-slate-400">Comparison vs SL-001 Requirement (6205-2RS · 25×52×15mm · 2RS)</div>
                    <h2 className="text-lg font-bold mt-0.5">Candidate: {compareResult.candidate_part_number}</h2>
                  </div>
                  <span className={`px-3 py-1 rounded-lg border text-xs font-bold ${STATUS_COLORS[compareResult.status] || ""}`}>
                    {compareResult.status}
                  </span>
                </div>

                {compareResult.rejection_reasons.length > 0 && (
                  <div className="p-3 rounded-lg bg-red-950/30 border border-red-500/40 text-xs text-red-200 space-y-1">
                    {compareResult.rejection_reasons.map((r, i) => <div key={i}>• {r}</div>)}
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="text-slate-400 border-b border-[#1E304F]">
                      <tr>
                        <th className="py-2 pr-4">Specification</th>
                        <th className="py-2 pr-4">SL-001 Required</th>
                        <th className="py-2 pr-4">Candidate Value</th>
                        <th className="py-2">Validation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1E304F]/60">
                      {Object.entries(compareResult.comparison_matrix).map(([key, row]) => (
                        <tr key={key}>
                          <td className="py-2 pr-4 font-mono text-slate-300">{key}</td>
                          <td className="py-2 pr-4">{String(row.requested ?? "—")}</td>
                          <td className="py-2 pr-4">{String(row.candidate ?? "MISSING")}</td>
                          <td className="py-2">
                            {row.status === "MATCH" ? (
                              <span className="inline-flex items-center gap-1 text-emerald-400 font-semibold">
                                <CheckCircle2 className="w-3.5 h-3.5" /> Match
                              </span>
                            ) : row.status === "MISMATCH" ? (
                              <span className="inline-flex items-center gap-1 text-red-400 font-semibold">
                                <XCircle className="w-3.5 h-3.5" /> Mismatch
                              </span>
                            ) : row.status === "MISSING" ? (
                              <span className="inline-flex items-center gap-1 text-amber-400 font-semibold">
                                <HelpCircle className="w-3.5 h-3.5" /> Missing
                              </span>
                            ) : (
                              <span className="text-slate-400">Info</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {dna && (
              <div className="cmd-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold">Canonical Digital DNA Fingerprint</span>
                  <span className="font-mono text-blue-400 break-all">{dna.fingerprint_hash}</span>
                </div>
                <pre className="p-4 rounded-lg bg-[#0B1220] border border-[#1E304F] text-[11px] font-mono text-slate-200 overflow-x-auto">
                  {JSON.stringify(dna.canonical_json, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
