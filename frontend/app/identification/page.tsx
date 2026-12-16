"use client";

import React, { useEffect, useState } from "react";
import { Cpu, FileText, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import type { IncidentItem } from "@/types";

interface ExtractionRecord {
  id: number;
  provider: string;
  method: string;
  raw_text: string;
  extracted_fields: Record<string, unknown>;
  evidence: string[];
  uncertainty_flags: string[];
  missing_fields: string[];
  confidence: number;
  requires_human_review: boolean;
}

export default function IdentificationReviewPage() {
  const { pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [selectedCode, setSelectedCode] = useState("SL-001");
  const [extractions, setExtractions] = useState<ExtractionRecord[]>([]);
  const [notes, setNotes] = useState("SKF 6205-2RS 25x52x15 QTY 10");
  const [file, setFile] = useState<File | null>(null);
  const [running, setRunning] = useState(false);

  async function loadIncident(code: string) {
    const res = await apiFetch<IncidentItem & { extractions: ExtractionRecord[] }>(`/api/requests/${code}`);
    setExtractions(res.extractions || []);
  }

  useEffect(() => {
    apiFetch<{ items: IncidentItem[] }>("/api/requests").then((r) => {
      setIncidents(r.items);
      if (r.items[0]) {
        const def = r.items.find((i) => i.incident_code === "SL-001")?.incident_code || r.items[0].incident_code;
        setSelectedCode(def);
        loadIncident(def);
      }
    });
  }, []);

  async function handleRunOCR(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    try {
      const fd = new FormData();
      fd.append("notes", notes);
      if (file) fd.append("file", file);
      await apiFetch(`/api/requests/${selectedCode}/identify`, { method: "POST", body: fd });
      await loadIncident(selectedCode);
      pushToast({ title: "Identification Completed", description: `OCR / parser extraction recorded for ${selectedCode}`, variant: "success" });
    } catch (err) {
      pushToast({ title: "Identification Failed", description: (err as Error).message, variant: "error" });
    } finally {
      setRunning(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Cpu className="w-6 h-6 text-blue-400" />
              AI & OCR Identification Review
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Upload component labels or documents; inspect extracted JSON, source evidence, uncertainty flags, and missing fields.
            </p>
          </div>
          <select
            value={selectedCode}
            onChange={(e) => {
              setSelectedCode(e.target.value);
              loadIncident(e.target.value);
            }}
            className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
          >
            {incidents.map((i) => <option key={i.id} value={i.incident_code}>{i.incident_code} — {i.title}</option>)}
          </select>
        </div>

        <form onSubmit={handleRunOCR} className="cmd-card p-5 grid md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="text-xs text-slate-300 font-medium flex items-center gap-1.5 mb-1">
              <Upload className="w-3.5 h-3.5 text-blue-400" /> Upload Label Photo / Text File
            </label>
            <input type="file" accept="image/*,.txt,.csv" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-xs text-slate-400 w-full" />
          </div>
          <div>
            <label className="text-xs text-slate-300 font-medium mb-1 block">Label Notes / Barcode Text</label>
            <input value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-xs text-white" />
          </div>
          <button disabled={running} className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold">
            {running ? "Running OCR..." : "Run Identification Agent"}
          </button>
        </form>

        <div className="space-y-4">
          {extractions.length === 0 ? (
            <div className="cmd-card p-6 text-xs text-slate-400">
              No OCR extractions yet for {selectedCode}. Upload a bearing label or run the Identification Agent above.
            </div>
          ) : (
            extractions.map((ex) => (
              <div key={ex.id} className="cmd-card p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-xs">
                    <FileText className="w-4 h-4 text-blue-400" />
                    <span className="font-semibold">Extraction #{ex.id}</span>
                    <span className="px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 font-mono">{ex.method}</span>
                    <span className="text-slate-400">Provider: {ex.provider}</span>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <span>Confidence: <strong>{Math.round(ex.confidence * 100)}%</strong></span>
                    {ex.requires_human_review && (
                      <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-semibold">
                        MANUAL REVIEW REQUIRED
                      </span>
                    )}
                  </div>
                </div>
                <div className="grid md:grid-cols-2 gap-4 text-xs">
                  <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                    <div className="font-semibold text-slate-300 mb-1.5">Extracted Structured JSON</div>
                    <pre className="text-[11px] font-mono text-emerald-300 overflow-x-auto">
                      {JSON.stringify(ex.extracted_fields, null, 2)}
                    </pre>
                  </div>
                  <div className="space-y-3">
                    <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                      <div className="font-semibold text-slate-300 mb-1">Source Evidence</div>
                      <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                        {ex.evidence.map((ev, idx) => <li key={idx}>{ev}</li>)}
                      </ul>
                    </div>
                    {ex.uncertainty_flags.length > 0 && (
                      <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-500/40">
                        <div className="font-semibold text-amber-300 mb-1">Uncertainty & Missing Fields</div>
                        <ul className="list-disc pl-4 space-y-0.5 text-amber-200">
                          {ex.uncertainty_flags.map((u, idx) => <li key={idx}>{u}</li>)}
                        </ul>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
