"use client";

import React, { useEffect, useState } from "react";
import { QrCode } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface PassportSummary {
  id: number;
  passport_code: string;
  part_number: string;
  manufacturer: string;
  batch_number: string;
  verification_status: string;
  qr_payload: string;
  disclaimer: string;
}

export default function PassportsPage() {
  const [passports, setPassports] = useState<PassportSummary[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [lookupCode, setLookupCode] = useState("PASS-2026-001");

  useEffect(() => {
    apiFetch<{ items: PassportSummary[] }>("/api/passports").then((r) => {
      setPassports(r.items);
      if (r.items[0]) inspect(r.items[0].passport_code);
    });
  }, []);

  async function inspect(code: string) {
    const res = await apiFetch<Record<string, unknown>>(`/api/passports/${code}`);
    setSelected(res);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <QrCode className="w-6 h-6 text-blue-400" />
              Digital Spare Part Passport
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Traceable batch records, Digital DNA, inspection history, and QR payload. QR alone does not replace physical inspection.
            </p>
          </div>
          <div className="flex gap-2 text-xs">
            <input value={lookupCode} onChange={(e) => setLookupCode(e.target.value)} className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-1.5 font-mono" />
            <button onClick={() => inspect(lookupCode)} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-semibold">Lookup</button>
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-5 text-xs">
          <div className="lg:col-span-4 space-y-2">
            {passports.map((p) => (
              <button key={p.id} onClick={() => inspect(p.passport_code)} className="w-full text-left cmd-card p-4 hover:border-blue-500">
                <div className="font-mono font-bold text-blue-400">{p.passport_code}</div>
                <div className="font-semibold text-white mt-0.5">{p.part_number} ({p.manufacturer})</div>
                <div className="text-slate-400">Batch: {p.batch_number}</div>
              </button>
            ))}
          </div>
          <div className="lg:col-span-8">
            {selected && (
              <div className="cmd-card p-5 space-y-4">
                <div className="flex justify-between items-center">
                  <h2 className="text-base font-bold font-mono text-white">{String(selected.passport_code)}</h2>
                  <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold">{String(selected.verification_status)}</span>
                </div>
                <p className="text-amber-300 text-[11px]">{String(selected.disclaimer)}</p>
                <div className="p-3 rounded bg-[#0B1220] border border-[#1E304F] font-mono text-[11px]">
                  QR Payload: {String(selected.qr_payload)}
                </div>
                <pre className="p-3 rounded bg-[#0B1220] border border-[#1E304F] text-[11px] font-mono overflow-x-auto">
                  {JSON.stringify({ digital_dna: selected.digital_dna, inspections: selected.inspection_records, ownership: selected.ownership_history }, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
