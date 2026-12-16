"use client";

import React, { useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import type { InventoryItem } from "@/types";

export default function SafeToSharePage() {
  const { pushToast } = useApp();
  const [items, setItems] = useState<InventoryItem[]>([]);

  async function load() {
    const res = await apiFetch<{ items: InventoryItem[] }>("/api/inventory?scope=own");
    setItems(res.items);
  }

  useEffect(() => {
    load();
  }, []);

  async function updateSafety(id: number, nextSafety: number) {
    try {
      await apiFetch(`/api/inventory/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ protected_safety_stock: Math.max(0, nextSafety) }),
      });
      await load();
      pushToast({ title: "Protected Safety Stock Updated", variant: "success" });
    } catch (err) {
      pushToast({ title: "Update Denied", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Shield className="w-6 h-6 text-emerald-400" />
            Safe-to-Share Inventory Engine
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Formula: Safe-to-Share = max(0, Physical Stock - Existing Reservations - Protected Safety Stock - Additional Commitments).
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-4 text-xs">
          {items.slice(0, 12).map((it) => {
            const phys = it.physical_qty ?? 0;
            const res = it.reserved_qty ?? 0;
            const prot = it.protected_safety_stock ?? 0;
            const comm = it.additional_committed_demand ?? 0;
            const pctShare = phys > 0 ? Math.round((it.safe_to_share_qty / phys) * 100) : 0;
            const pctProt = phys > 0 ? Math.round((prot / phys) * 100) : 0;
            return (
              <div key={it.id} className="cmd-card p-4 space-y-3">
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-mono font-bold text-white">{it.part_number} · {it.inventory_code}</div>
                    <div className="text-slate-400">{it.part_name}</div>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold">
                    {it.safe_to_share_qty} Shareable
                  </span>
                </div>
                <div className="w-full h-3 rounded-full bg-[#0B1220] overflow-hidden flex border border-[#1E304F]">
                  <div style={{ width: `${pctProt}%` }} className="bg-amber-500" title="Protected Safety Stock" />
                  <div style={{ width: `${pctShare}%` }} className="bg-emerald-500" title="Safe-to-Share" />
                </div>
                <div className="grid grid-cols-4 gap-2 text-center font-mono">
                  <div className="p-1.5 rounded bg-[#0B1220]">Phys: {phys}</div>
                  <div className="p-1.5 rounded bg-[#0B1220]">Res: {res}</div>
                  <div className="p-1.5 rounded bg-[#0B1220] text-amber-400">Prot: {prot}</div>
                  <div className="p-1.5 rounded bg-[#0B1220]">Comm: {comm}</div>
                </div>
                <div className="flex items-center justify-between pt-1">
                  <span className="text-slate-400">Adjust Protected Stock:</span>
                  <div className="flex gap-1.5">
                    <button onClick={() => updateSafety(it.id, prot - 1)} className="px-2 py-1 rounded border border-[#1E304F] hover:bg-[#18263E]">-1</button>
                    <button onClick={() => updateSafety(it.id, prot + 1)} className="px-2 py-1 rounded border border-[#1E304F] hover:bg-[#18263E]">+1</button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AppShell>
  );
}
