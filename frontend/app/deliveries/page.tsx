"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, KeyRound, Power, Truck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";
import type { IncidentItem } from "@/types";

interface OrderRow {
  id: number;
  order_code: string;
  incident_id: number;
  supplier_org_name: string;
  quantity: number;
  total_amount: number;
  order_type: string;
  status: string;
  delivery: {
    id: number;
    delivery_code: string;
    pickup_location: string;
    destination_location: string;
    status: string;
    estimated_arrival_minutes: number;
    otp_verified: boolean;
    otp_demo_hint: string | null;
    is_simulated: boolean;
    delay_reason: string | null;
    events: Array<{ status: string; notes: string; created_at: string }>;
  } | null;
}

export default function DeliveriesPage() {
  const { pushToast } = useApp();
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<IncidentItem | null>(null);
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [otpInputs, setOtpInputs] = useState<Record<number, string>>({});

  async function load(incId?: number) {
    const incRes = await apiFetch<{ items: IncidentItem[] }>("/api/requests");
    setIncidents(incRes.items);
    const target = incRes.items.find((i) => i.id === incId) || incRes.items.find((i) => i.incident_code === "SL-001") || incRes.items[0];
    setSelectedIncident(target || null);
    if (target) {
      const ordRes = await apiFetch<{ items: OrderRow[] }>(`/api/orders?incident_id=${target.id}`);
      setOrders(ordRes.items);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function updateStatus(deliveryId: number, status: string) {
    try {
      await apiFetch(`/api/deliveries/${deliveryId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          delay_reason: status === "DELAYED" ? "Traffic congestion near MIDC gate" : undefined,
          revised_eta_minutes: status === "DELAYED" ? 35 : undefined,
        }),
      });
      await load(selectedIncident?.id);
      pushToast({ title: `Delivery Status: ${status}`, variant: "info" });
    } catch (err) {
      pushToast({ title: "Update Failed", description: (err as Error).message, variant: "error" });
    }
  }

  async function verifyOtp(deliveryId: number, fallbackOtp?: string | null) {
    const otp_code = otpInputs[deliveryId] || fallbackOtp || "";
    try {
      await apiFetch(`/api/deliveries/${deliveryId}/verify-otp`, {
        method: "POST",
        body: JSON.stringify({ otp_code }),
      });
      await load(selectedIncident?.id);
      pushToast({ title: "OTP Handover Verified", variant: "success" });
    } catch (err) {
      pushToast({ title: "OTP Verification Failed", description: (err as Error).message, variant: "error" });
    }
  }

  async function confirmRestart() {
    if (!selectedIncident) return;
    try {
      await apiFetch(`/api/requests/${selectedIncident.incident_code}/restart-confirmation`, {
        method: "POST",
        body: JSON.stringify({ notes: "Installation verified by engineer; spindle operational." }),
      });
      await load(selectedIncident.id);
      pushToast({ title: "Production Restart Confirmed", description: "Downtime timer stopped.", variant: "success" });
    } catch (err) {
      pushToast({ title: "Restart Confirmation Denied", description: (err as Error).message, variant: "error" });
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Truck className="w-6 h-6 text-blue-400" />
              Simulated Delivery Tracker, OTP Handover & Restart
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Parallel shipments with manual/simulated status milestones (not live GPS). Production restart requires authorized engineering sign-off.
            </p>
          </div>
          {selectedIncident && (
            <select
              value={selectedIncident.id}
              onChange={(e) => load(Number(e.target.value))}
              className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-3 py-2 text-xs"
            >
              {incidents.map((i) => <option key={i.id} value={i.id}>{i.incident_code} — {i.status}</option>)}
            </select>
          )}
        </div>

        {selectedIncident && (
          <div className="cmd-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="text-xs space-y-1">
              <div className="font-mono text-blue-400 font-bold">{selectedIncident.incident_code} · {selectedIncident.status}</div>
              <div className="text-sm font-semibold text-white">{selectedIncident.title}</div>
              <div className="text-slate-400">
                Delivery completion does not automatically mark production restarted.
              </div>
            </div>
            <button
              onClick={confirmRestart}
              disabled={selectedIncident.status === "RESOLVED"}
              className="px-5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-bold flex items-center gap-2 shrink-0"
            >
              <Power className="w-4 h-4" />
              {selectedIncident.status === "RESOLVED" ? "Production Restarted (Timer Stopped)" : "Confirm Installation & Restart Production"}
            </button>
          </div>
        )}

        {orders.length === 0 ? (
          <div className="cmd-card p-6 text-xs text-slate-400">
            No reserved orders yet for this incident. Complete Technical + Procurement Approvals and Reserve Inventory first.
          </div>
        ) : (
          <div className="grid lg:grid-cols-2 gap-4">
            {orders.map((ord) => {
              const del = ord.delivery;
              return (
                <div key={ord.id} className="cmd-card p-5 space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-blue-400">{ord.order_code} · {ord.order_type}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 font-semibold">{ord.status}</span>
                  </div>
                  <div className="text-sm font-semibold text-white">
                    {ord.supplier_org_name} ({ord.quantity} units)
                  </div>
                  {del && (
                    <>
                      <div className="p-3 rounded-lg bg-[#0B1220] border border-[#1E304F] space-y-1">
                        <div className="flex justify-between">
                          <span className="text-slate-400">Delivery: <strong className="text-white">{del.delivery_code}</strong></span>
                          <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 font-mono text-[10px]">
                            SIMULATED ROUTE · {del.estimated_arrival_minutes}m ETA
                          </span>
                        </div>
                        <div className="text-slate-400">From: {del.pickup_location}</div>
                        <div className="text-slate-400">To: {del.destination_location}</div>
                        <div className="font-semibold text-blue-400 pt-1">Milestone: {del.status}</div>
                        {del.delay_reason && (
                          <div className="text-amber-300 flex items-center gap-1">
                            <AlertTriangle className="w-3.5 h-3.5" /> {del.delay_reason}
                          </div>
                        )}
                      </div>

                      {del.status !== "CANCELLED" && (
                        <div className="space-y-2">
                          <div className="flex flex-wrap gap-1.5">
                            {["PREPARING", "PICKED_UP", "IN_TRANSIT", "DELAYED", "DELIVERED"].map((st) => (
                              <button
                                key={st}
                                onClick={() => updateStatus(del.id, st)}
                                className="px-2 py-1 rounded border border-[#1E304F] bg-[#0B1220] hover:border-blue-500 text-[11px]"
                              >
                                {st}
                              </button>
                            ))}
                          </div>
                          <div className="flex items-center gap-2 pt-1">
                            <KeyRound className="w-4 h-4 text-amber-400 shrink-0" />
                            {del.otp_verified ? (
                              <span className="text-emerald-400 font-semibold inline-flex items-center gap-1">
                                <CheckCircle2 className="w-3.5 h-3.5" /> Handover OTP Verified
                              </span>
                            ) : (
                              <>
                                <input
                                  placeholder={del.otp_demo_hint ? `Demo OTP: ${del.otp_demo_hint}` : "Enter 6-digit OTP"}
                                  value={otpInputs[del.id] ?? del.otp_demo_hint ?? ""}
                                  onChange={(e) => setOtpInputs({ ...otpInputs, [del.id]: e.target.value })}
                                  className="rounded border border-[#1E304F] bg-[#0B1220] px-2.5 py-1 text-xs w-44 font-mono"
                                />
                                <button
                                  onClick={() => verifyOtp(del.id, del.otp_demo_hint)}
                                  className="px-3 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold"
                                >
                                  Verify OTP
                                </button>
                              </>
                            )}
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
