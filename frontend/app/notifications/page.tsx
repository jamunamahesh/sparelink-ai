"use client";

import React, { useEffect, useState } from "react";
import { Bell, Check } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface Notif {
  id: number;
  event_type: string;
  severity: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export default function NotificationsPage() {
  const [items, setItems] = useState<Notif[]>([]);

  async function load() {
    const res = await apiFetch<{ items: Notif[] }>("/api/notifications");
    setItems(res.items);
  }

  useEffect(() => {
    load();
  }, []);

  async function markRead(id: number) {
    await apiFetch(`/api/notifications/${id}/read`, { method: "PATCH" });
    await load();
  }

  return (
    <AppShell>
      <div className="max-w-3xl mx-auto space-y-5">
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Bell className="w-6 h-6 text-blue-400" />
          Notifications & Recovery Alerts
        </h1>
        <div className="space-y-3 text-xs">
          {items.map((n) => (
            <div key={n.id} className={`cmd-card p-4 flex items-start justify-between gap-4 ${n.is_read ? "opacity-65" : "border-blue-500/40"}`}>
              <div>
                <div className="font-semibold text-white text-sm">{n.title}</div>
                <p className="text-slate-300 mt-1">{n.message}</p>
                <div className="text-[11px] text-slate-500 mt-1 font-mono">
                  {n.event_type} · {new Date(n.created_at).toLocaleString()}
                </div>
              </div>
              {!n.is_read && (
                <button onClick={() => markRead(n.id)} className="px-2.5 py-1 rounded border border-[#1E304F] hover:bg-blue-600 hover:text-white inline-flex items-center gap-1 shrink-0">
                  <Check className="w-3.5 h-3.5" /> Read
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
