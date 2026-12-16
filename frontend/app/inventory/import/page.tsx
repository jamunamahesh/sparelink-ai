"use client";

import React, { useState } from "react";
import { CheckCircle2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";

interface ImportPreview {
  import_id: number;
  source_type: string;
  requires_human_review: boolean;
  parsed_rows: Array<Record<string, unknown>>;
  duplicate_warnings: Array<{ part_number: string; message: string }>;
  error_rows: Array<{ row: number; error: string }>;
}

export default function InventoryImportPage() {
  const { pushToast } = useApp();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [uploading, setUploading] = useState(false);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<ImportPreview>("/api/inventory/import", { method: "POST", body: fd });
      setPreview(res);
      pushToast({ title: "Import Parsed", description: `${res.parsed_rows.length} rows staged for review`, variant: "info" });
    } catch (err) {
      pushToast({ title: "Import Failed", description: (err as Error).message, variant: "error" });
    } finally {
      setUploading(false);
    }
  }

  async function handleConfirm() {
    if (!preview) return;
    try {
      const res = await apiFetch<{ published_count: number }>("/api/inventory/import/confirm", {
        method: "POST",
        body: JSON.stringify({ import_id: preview.import_id, rows: preview.parsed_rows }),
      });
      pushToast({ title: "Inventory Published", description: `Published ${res.published_count} records`, variant: "success" });
      setPreview(null);
    } catch (err) {
      pushToast({ title: "Publish Failed", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6 max-w-5xl mx-auto">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Upload className="w-6 h-6 text-blue-400" />
            Hidden Inventory Intelligence (CSV / Excel / Handwritten OCR)
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Digitize legacy spreadsheets or register scans with duplicate detection and mandatory human approval before publication.
          </p>
        </div>

        <form onSubmit={handleUpload} className="cmd-card p-5 flex flex-wrap items-center gap-4 text-xs">
          <input type="file" accept=".csv,.xlsx,.xlsm,image/*,.txt" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-slate-300" />
          <button disabled={!file || uploading} className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold disabled:opacity-50">
            {uploading ? "Parsing..." : "Parse & Preview Import"}
          </button>
        </form>

        {preview && (
          <div className="cmd-card p-5 space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <div>
                <span className="font-bold text-sm">Import Preview #{preview.import_id}</span>
                <span className="ml-2 px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 font-mono">{preview.source_type}</span>
              </div>
              <button onClick={handleConfirm} className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" /> Approve & Publish Inventory
              </button>
            </div>
            {preview.duplicate_warnings.length > 0 && (
              <div className="p-3 rounded bg-amber-950/30 border border-amber-500/40 text-amber-200">
                Duplicate warnings: {preview.duplicate_warnings.map((d) => `${d.part_number} (${d.message})`).join("; ")}
              </div>
            )}
            <pre className="p-3 rounded bg-[#0B1220] border border-[#1E304F] text-[11px] font-mono overflow-x-auto">
              {JSON.stringify(preview.parsed_rows, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </AppShell>
  );
}
