"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, Mic, QrCode, Upload, Zap } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";

interface AssetMeta {
  factories: Array<{ id: number; name: string; city: string }>;
  machines: Array<{ id: number; factory_id: number; code: string; name: string; hourly_downtime_cost: number }>;
  production_lines: Array<{ id: number; factory_id: number; code: string; name: string }>;
}

export default function RaiseSOSPage() {
  const router = useRouter();
  const { pushToast } = useApp();
  const [assets, setAssets] = useState<AssetMeta>({ factories: [], machines: [], production_lines: [] });
  const [title, setTitle] = useState("Main Spindle Bearing Emergency Replacement");
  const [factoryId, setFactoryId] = useState<number>(1);
  const [machineId, setMachineId] = useState<number>(1);
  const [urgency, setUrgency] = useState("CRITICAL");
  const [hourlyLoss, setHourlyLoss] = useState(50000);
  const [partCategory, setPartCategory] = useState("bearing");
  const [manufacturer, setManufacturer] = useState("SKF");
  const [partNumber, setPartNumber] = useState("6205-2RS");
  const [quantity, setQuantity] = useState(10);
  const [bore, setBore] = useState("25");
  const [od, setOd] = useState("52");
  const [width, setWidth] = useState("15");
  const [sealType, setSealType] = useState("2RS");
  const [barcode, setBarcode] = useState("");
  const [voiceTranscript, setVoiceTranscript] = useState("");
  const [notes, setNotes] = useState("Coolant spray environment; double rubber seal mandatory.");
  const [labelFile, setLabelFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiFetch<AssetMeta>("/api/requests/metadata/assets")
      .then((res) => {
        setAssets(res);
        if (res.factories[0]) setFactoryId(res.factories[0].id);
        if (res.machines[0]) setMachineId(res.machines[0].id);
      })
      .catch(() => {});
  }, []);

  function startVoiceInput() {
    const SpeechRecognition = (window as unknown as Record<string, unknown>).webkitSpeechRecognition || (window as unknown as Record<string, unknown>).SpeechRecognition;
    if (!SpeechRecognition) {
      setVoiceTranscript("Urgent 10 units SKF 6205-2RS 25x52x15 double rubber seal bearing needed on CNC Spindle A1.");
      pushToast({ title: "Voice Fallback Used", description: "Browser speech API unavailable; populated sample transcript for editing.", variant: "info" });
      return;
    }
    const rec = new (SpeechRecognition as new () => { lang: string; onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void; start: () => void })();
    rec.lang = "en-IN";
    rec.onresult = (e) => {
      const text = e.results[0]?.[0]?.transcript || "";
      setVoiceTranscript(text);
    };
    rec.start();
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const created = await apiFetch<{ incident_code: string }>("/api/requests", {
        method: "POST",
        body: JSON.stringify({
          title,
          factory_id: factoryId,
          machine_id: machineId,
          urgency,
          hourly_production_loss: Number(hourlyLoss),
          traditional_recovery_hours: 24,
          installation_duration_minutes: 15,
          part_category: partCategory,
          manufacturer,
          part_number: partNumber,
          required_quantity: Number(quantity),
          technical_specs: {
            ...(bore ? { bore_diameter_mm: Number(bore) } : {}),
            ...(od ? { outer_diameter_mm: Number(od) } : {}),
            ...(width ? { width_mm: Number(width) } : {}),
            ...(sealType ? { seal_type: sealType } : {}),
          },
          input_notes: notes,
          voice_transcript: voiceTranscript || undefined,
          barcode_value: barcode || undefined,
        }),
      });

      const fd = new FormData();
      if (notes) fd.append("notes", notes);
      if (barcode) fd.append("barcode", barcode);
      if (voiceTranscript) fd.append("voice_transcript", voiceTranscript);
      if (labelFile) fd.append("file", labelFile);
      await apiFetch(`/api/requests/${created.incident_code}/identify`, { method: "POST", body: fd });
      await apiFetch(`/api/requests/${created.incident_code}/optimize`, { method: "POST" });

      pushToast({
        title: `Emergency SOS ${created.incident_code} Triggered`,
        description: "Identification & Split-Sourcing Optimization completed.",
        variant: "success",
      });
      router.push(`/plans?incident=${created.incident_code}`);
    } catch (err) {
      pushToast({ title: "SOS Submission Failed", description: (err as Error).message, variant: "error" });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell>
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-red-500/20 border border-red-500/40 text-red-400">
            <AlertTriangle className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Raise Emergency SOS Request</h1>
            <p className="text-xs text-slate-400">
              Multimodal spare-part intake: text, photo/label OCR, barcode/QR, and voice transcript.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="cmd-card p-6 space-y-6 text-sm">
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="text-xs text-slate-300 font-medium">Incident Title</label>
              <input required value={title} onChange={(e) => setTitle(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Factory</label>
              <select value={factoryId} onChange={(e) => setFactoryId(Number(e.target.value))} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                {assets.factories.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.city})</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Failed Machine</label>
              <select value={machineId} onChange={(e) => setMachineId(Number(e.target.value))} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                {assets.machines.map((m) => <option key={m.id} value={m.id}>{m.code} — {m.name}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Urgency</label>
              <select value={urgency} onChange={(e) => setUrgency(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                <option value="CRITICAL">CRITICAL (Line Down)</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Hourly Production Loss (₹/hr)</label>
              <input type="number" min={100} required value={hourlyLoss} onChange={(e) => setHourlyLoss(Number(e.target.value))} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
          </div>

          <div className="border-t border-[#1E304F] pt-5 grid sm:grid-cols-4 gap-4">
            <div>
              <label className="text-xs text-slate-300 font-medium">Part Category</label>
              <select value={partCategory} onChange={(e) => setPartCategory(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                {["bearing", "motor", "sensor", "belt", "valve", "pump", "gear", "seal", "electrical"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Manufacturer</label>
              <input value={manufacturer} onChange={(e) => setManufacturer(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Part Number</label>
              <input value={partNumber} onChange={(e) => setPartNumber(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300 font-medium">Required Quantity</label>
              <input type="number" min={1} required value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
          </div>

          <div className="grid sm:grid-cols-4 gap-4">
            <div>
              <label className="text-xs text-slate-300">Bore Diameter (mm)</label>
              <input value={bore} onChange={(e) => setBore(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300">Outer Diameter (mm)</label>
              <input value={od} onChange={(e) => setOd(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300">Width (mm)</label>
              <input value={width} onChange={(e) => setWidth(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300">Seal Type</label>
              <input value={sealType} onChange={(e) => setSealType(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
          </div>

          {/* Multimodal inputs */}
          <div className="border-t border-[#1E304F] pt-5 grid sm:grid-cols-3 gap-4">
            <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1E304F]">
              <label className="text-xs font-medium text-slate-300 flex items-center gap-1.5 mb-2">
                <Upload className="w-3.5 h-3.5 text-blue-400" />
                Component Label / Photo (OCR)
              </label>
              <input
                type="file"
                accept="image/*,.txt,.pdf"
                onChange={(e) => setLabelFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-400 w-full"
              />
            </div>
            <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1E304F]">
              <label className="text-xs font-medium text-slate-300 flex items-center gap-1.5 mb-2">
                <QrCode className="w-3.5 h-3.5 text-amber-400" />
                Barcode / QR Value
              </label>
              <input
                placeholder="e.g. SKF-6205-2RS-25X52X15"
                value={barcode}
                onChange={(e) => setBarcode(e.target.value)}
                className="w-full rounded border border-[#1E304F] bg-[#111C2E] px-2.5 py-1.5 text-xs text-white"
              />
            </div>
            <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1E304F]">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-slate-300 flex items-center gap-1.5">
                  <Mic className="w-3.5 h-3.5 text-emerald-400" />
                  Voice Description
                </span>
                <button type="button" onClick={startVoiceInput} className="text-[11px] text-blue-400 hover:underline">
                  Capture Voice
                </button>
              </div>
              <input
                placeholder="Spoken breakdown description..."
                value={voiceTranscript}
                onChange={(e) => setVoiceTranscript(e.target.value)}
                className="w-full rounded border border-[#1E304F] bg-[#111C2E] px-2.5 py-1.5 text-xs text-white"
              />
            </div>
          </div>

          <div>
            <label className="text-xs text-slate-300 font-medium">Operating Notes</label>
            <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold flex items-center justify-center gap-2 disabled:opacity-60"
          >
            <Zap className="w-4 h-4" />
            {submitting ? "Running Identification & Optimization..." : "Trigger Emergency SOS & Generate Recovery Plans"}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
