"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, PackageCheck, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/utils";

interface SupplierRequestItem {
  incident_id: number;
  incident_code: string;
  title: string;
  status: string;
  urgency: string;
  requesting_org: string;
  part_category: string;
  part_number: string;
  required_quantity: number;
  my_offers: Array<{
    id: number;
    inventory_id: number;
    confirmed_qty: number;
    unit_price: number;
    delivery_minutes: number;
    offer_type: string;
    status: string;
  }>;
  matching_own_inventory: Array<{
    id: number;
    inventory_code: string;
    part_number: string;
    physical_qty: number;
    safe_to_share_qty: number;
    unit_price: number;
  }>;
}

export default function SupplierPortalPage() {
  const { user, pushToast } = useApp();
  const [items, setItems] = useState<SupplierRequestItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const res = await apiFetch<{ items: SupplierRequestItem[] }>("/api/supplier/requests");
      setItems(res.items);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  useEffect(() => {
    load();
  }, [user?.role]);

  async function submitOffer(incCode: string, invId: number, maxShareable: number, price: number) {
    try {
      await apiFetch(`/api/requests/${incCode}/offers`, {
        method: "POST",
        body: JSON.stringify({
          inventory_id: invId,
          confirmed_qty: Math.max(1, maxShareable),
          unit_price: price,
          transport_cost: 300,
          prep_minutes: 5,
          delivery_minutes: 25,
          offer_type: "PURCHASE",
          valid_for_minutes: 180,
          comments: "Confirmed via Supplier Portal",
        }),
      });
      await load();
      pushToast({ title: "Stock Confirmed & Quotation Sent", variant: "success" });
    } catch (err) {
      pushToast({ title: "Offer Rejected", description: (err as Error).message, variant: "error" });
    }
  }

  async function cancelOffer(offerId: number) {
    try {
      await apiFetch(`/api/offers/${offerId}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason: "Supplier cancelled via Supplier Portal", cancellation_elapsed_minutes: 0 }),
      });
      await load();
      pushToast({ title: "Offer Cancelled — Self-Healing Replan Triggered", variant: "warning" });
    } catch (err) {
      pushToast({ title: "Cancel Failed", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <PackageCheck className="w-6 h-6 text-blue-400" />
            Supplier & Partner Store Portal
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Incoming emergency SOS requests, physical stock confirmations, quotations, and cancellation handling.
          </p>
        </div>

        {error ? (
          <div className="cmd-card p-5 border-amber-500/40 text-xs text-amber-300">
            {error}. Switch to a <code className="text-white">supplier</code> or <code className="text-white">storekeeper</code> role in the top bar to manage supplier confirmations.
          </div>
        ) : (
          <div className="space-y-4">
            {items.map((item) => (
              <div key={item.incident_id} className="cmd-card p-5 space-y-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-blue-400 text-sm">{item.incident_code}</span>
                    <span className="ml-2 font-semibold text-white text-sm">{item.title}</span>
                    <div className="text-slate-400 mt-0.5">
                      Requesting: {item.requesting_org} · Need {item.required_quantity}× {item.part_number || item.part_category}
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-red-500/20 text-red-300 font-semibold">{item.urgency}</span>
                </div>

                {item.my_offers.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-slate-400 font-semibold">Your Submitted Offers</div>
                    {item.my_offers.map((o) => (
                      <div key={o.id} className="flex items-center justify-between p-2.5 rounded bg-[#0B1220] border border-[#1E304F]">
                        <span>
                          Offer #{o.id}: <strong>{o.confirmed_qty} units</strong> @ {formatINR(o.unit_price)} · {o.delivery_minutes}m ·{" "}
                          <strong className={o.status === "CONFIRMED" ? "text-emerald-400" : "text-red-400"}>{o.status}</strong>
                        </span>
                        {o.status === "CONFIRMED" && (
                          <button
                            onClick={() => cancelOffer(o.id)}
                            className="px-2.5 py-1 rounded border border-red-500/40 text-red-400 hover:bg-red-500/10 inline-flex items-center gap-1"
                          >
                            <XCircle className="w-3.5 h-3.5" /> Cancel Offer
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {item.matching_own_inventory.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-slate-400 font-semibold">Your Matching Safe-to-Share Inventory</div>
                    <div className="grid sm:grid-cols-2 gap-2">
                      {item.matching_own_inventory.map((inv) => (
                        <div key={inv.id} className="p-2.5 rounded bg-[#0B1220] border border-[#1E304F] flex items-center justify-between">
                          <div>
                            <div className="font-mono font-bold text-white">{inv.part_number} ({inv.inventory_code})</div>
                            <div className="text-slate-400">
                              Physical: {inv.physical_qty} · Safe-to-Share: <strong className="text-emerald-400">{inv.safe_to_share_qty}</strong>
                            </div>
                          </div>
                          {inv.safe_to_share_qty > 0 && (
                            <button
                              onClick={() => submitOffer(item.incident_code, inv.id, inv.safe_to_share_qty, inv.unit_price)}
                              className="px-2.5 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold inline-flex items-center gap-1"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Stock
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
