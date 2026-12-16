"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Boxes, Plus, Search, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import type { InventoryItem } from "@/types";

export default function InventoryManagementPage() {
  const { pushToast } = useApp();
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [search, setSearch] = useState("");
  const [scope, setScope] = useState<"own" | "shareable">("own");
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    part_number: "6205-2RS",
    name: "Deep Groove Ball Bearing 6205-2RS",
    category: "bearing",
    manufacturer: "SKF",
    warehouse_location: "Store Rack A1",
    physical_qty: 10,
    protected_safety_stock: 4,
    unit_price: 420,
  });

  const load = React.useCallback(async () => {
    const q = new URLSearchParams({ scope });
    if (search.trim()) q.set("search", search.trim());
    const res = await apiFetch<{ items: InventoryItem[] }>(`/api/inventory?${q.toString()}`);
    setItems(res.items);
  }, [scope, search]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/inventory", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          physical_qty: Number(form.physical_qty),
          protected_safety_stock: Number(form.protected_safety_stock),
          unit_price: Number(form.unit_price),
        }),
      });
      setShowAdd(false);
      await load();
      pushToast({ title: "Inventory Added", variant: "success" });
    } catch (err) {
      pushToast({ title: "Create Failed", description: (err as Error).message, variant: "error" });
    }
  }

  async function handleArchive(id: number) {
    try {
      await apiFetch(`/api/inventory/${id}`, { method: "DELETE" });
      await load();
      pushToast({ title: "Inventory Archived", variant: "info" });
    } catch (err) {
      pushToast({ title: "Archive Blocked", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Boxes className="w-6 h-6 text-blue-400" />
              Inventory Management
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Organization-isolated inventory CRUD. External organizations see only verified Safe-to-Share availability.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/inventory/import" className="px-3.5 py-2 rounded-lg border border-[#1E304F] bg-[#111C2E] text-xs font-semibold inline-flex items-center gap-1.5">
              <Upload className="w-3.5 h-3.5" /> CSV / Excel / OCR Import
            </Link>
            <button onClick={() => setShowAdd((s) => !s)} className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold inline-flex items-center gap-1.5">
              <Plus className="w-3.5 h-3.5" /> Add Part Stock
            </button>
          </div>
        </div>

        {showAdd && (
          <form onSubmit={handleCreate} className="cmd-card p-5 grid sm:grid-cols-4 gap-3 text-xs">
            <input placeholder="Part Number" required value={form.part_number} onChange={(e) => setForm({ ...form, part_number: e.target.value })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input placeholder="Part Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input placeholder="Manufacturer" required value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input placeholder="Location" required value={form.warehouse_location} onChange={(e) => setForm({ ...form, warehouse_location: e.target.value })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input type="number" placeholder="Physical Qty" required value={form.physical_qty} onChange={(e) => setForm({ ...form, physical_qty: Number(e.target.value) })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input type="number" placeholder="Protected Safety Stock" required value={form.protected_safety_stock} onChange={(e) => setForm({ ...form, protected_safety_stock: Number(e.target.value) })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <input type="number" placeholder="Unit Price" required value={form.unit_price} onChange={(e) => setForm({ ...form, unit_price: Number(e.target.value) })} className="rounded border border-[#1E304F] bg-[#0B1220] px-3 py-2" />
            <button className="rounded bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-3 py-2">Save Stock</button>
          </form>
        )}

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="flex rounded-lg border border-[#1E304F] overflow-hidden">
            <button onClick={() => setScope("own")} className={`px-3 py-1.5 font-medium ${scope === "own" ? "bg-blue-600 text-white" : "bg-[#111C2E]"}`}>
              Own Organization Stock
            </button>
            <button onClick={() => setScope("shareable")} className={`px-3 py-1.5 font-medium ${scope === "shareable" ? "bg-blue-600 text-white" : "bg-[#111C2E]"}`}>
              Network Shareable Discovery
            </button>
          </div>
          <div className="flex items-center gap-2 flex-1 max-w-sm">
            <input
              placeholder="Search part number, name, manufacturer..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-1.5"
            />
            <button onClick={load} className="px-3 py-1.5 rounded-lg bg-[#18263E] hover:bg-blue-600 text-white">
              <Search className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div className="cmd-card p-5 overflow-x-auto text-xs">
          <table className="w-full text-left">
            <thead className="text-slate-400 border-b border-[#1E304F]">
              <tr>
                <th className="py-2 pr-4">Code</th>
                <th className="py-2 pr-4">Organization</th>
                <th className="py-2 pr-4">Part</th>
                <th className="py-2 pr-4">Physical / Reserved / Protected</th>
                <th className="py-2 pr-4">Safe-to-Share</th>
                <th className="py-2 pr-4">Price</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E304F]/60">
              {items.map((it) => (
                <tr key={it.id}>
                  <td className="py-2 pr-4 font-mono text-blue-400">{it.inventory_code}</td>
                  <td className="py-2 pr-4">{it.organization_name}</td>
                  <td className="py-2 pr-4">
                    <div className="font-mono font-bold text-white">{it.part_number}</div>
                    <div className="text-slate-400">{it.part_name}</div>
                  </td>
                  <td className="py-2 pr-4 font-mono">
                    {it.physical_qty !== undefined ? `${it.physical_qty} / ${it.reserved_qty} / ${it.protected_safety_stock}` : "Private"}
                  </td>
                  <td className="py-2 pr-4 font-bold text-emerald-400">{it.safe_to_share_qty}</td>
                  <td className="py-2 pr-4">{formatINR(it.unit_price)}</td>
                  <td className="py-2 pr-4">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${it.confirmation_status === "CONFIRMED" ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"}`}>
                      {it.confirmation_status}
                    </span>
                    {it.is_dormant && <span className="ml-1 px-1.5 py-0.5 rounded bg-slate-700 text-slate-300 text-[10px]">DORMANT</span>}
                  </td>
                  <td className="py-2">
                    {it.physical_qty !== undefined && (
                      <button onClick={() => handleArchive(it.id)} className="text-red-400 hover:underline inline-flex items-center gap-1">
                        <Trash2 className="w-3.5 h-3.5" /> Archive
                      </button>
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
