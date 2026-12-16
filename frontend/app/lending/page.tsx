"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Repeat } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";

interface BorrowingRow {
  id: number;
  agreement_code: string;
  lending_org_name: string;
  receiving_org_name: string;
  part_number: string;
  agreement_type: string;
  quantity: number;
  return_terms: string;
  deposit_or_replacement_cost: number;
  lender_approved: boolean;
  receiver_approved: boolean;
  status: string;
  delivery_status: string;
}

export default function LendingExchangePage() {
  const { pushToast } = useApp();
  const [rows, setRows] = useState<BorrowingRow[]>([]);

  async function load() {
    const res = await apiFetch<{ items: BorrowingRow[] }>("/api/borrowing");
    setRows(res.items);
  }

  useEffect(() => {
    load();
  }, []);

  async function act(id: number, action: string) {
    try {
      await apiFetch(`/api/borrowing/${id}`, { method: "PATCH", body: JSON.stringify({ action }) });
      await load();
      pushToast({ title: "Mutual Aid Agreement Updated", variant: "success" });
    } catch (err) {
      pushToast({ title: "Action Blocked", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Repeat className="w-6 h-6 text-blue-400" />
            Factory-to-Factory Industrial Mutual Aid & Lending
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Supports lending, exchange, and replacement-based borrowing agreements requiring dual-organization approval.
          </p>
        </div>

        <div className="space-y-4">
          {rows.map((b) => (
            <div key={b.id} className="cmd-card p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-blue-400 text-sm">{b.agreement_code}</span>
                  <span className="ml-2 px-2 py-0.5 rounded bg-slate-800 text-slate-200">{b.agreement_type}</span>
                </div>
                <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold">{b.status}</span>
              </div>
              <div className="grid sm:grid-cols-3 gap-3">
                <div>Lending Org: <strong className="text-white">{b.lending_org_name}</strong></div>
                <div>Receiving Org: <strong className="text-white">{b.receiving_org_name}</strong></div>
                <div>Part & Qty: <strong className="text-white">{b.quantity}× {b.part_number}</strong></div>
              </div>
              <div className="text-slate-400">
                Terms: {b.return_terms} · Replacement Value: {formatINR(b.deposit_or_replacement_cost)}
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#1E304F]">
                <span>Lender Approved: <strong>{b.lender_approved ? "YES" : "NO"}</strong></span>
                <span>· Receiver Approved: <strong>{b.receiver_approved ? "YES" : "NO"}</strong></span>
                <div className="ml-auto flex gap-2">
                  {!b.lender_approved && (
                    <button onClick={() => act(b.id, "approve_lender")} className="px-3 py-1 rounded bg-blue-600 text-white font-semibold">Approve Lender</button>
                  )}
                  {!b.receiver_approved && (
                    <button onClick={() => act(b.id, "approve_receiver")} className="px-3 py-1 rounded bg-emerald-600 text-white font-semibold">Approve Receiver</button>
                  )}
                  {b.status === "ACTIVE" && b.delivery_status !== "DELIVERED" && (
                    <button onClick={() => act(b.id, "mark_delivered")} className="px-3 py-1 rounded border border-[#1E304F]">Mark Delivered</button>
                  )}
                  {b.status === "ACTIVE" && (
                    <button onClick={() => act(b.id, "confirm_return")} className="px-3 py-1 rounded bg-emerald-600 text-white font-semibold inline-flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Return / Replacement
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
