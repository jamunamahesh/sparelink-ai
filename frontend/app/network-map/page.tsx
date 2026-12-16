"use client";

import React, { useEffect, useRef, useState } from "react";
import { Map as MapIcon } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface NetworkOrg {
  id: number;
  code: string;
  name: string;
  org_type: string;
  city: string;
  latitude: number;
  longitude: number;
  trust_score: number;
  verified: boolean;
  shareable_inventory_units: number;
  borrowing_eligible_items: number;
}

interface PriorityItem {
  incident_code: string;
  title: string;
  organization_name: string;
  urgency: string;
  priority_score: number;
  waiting_minutes: number;
}

export default function NetworkMapPage() {
  const [orgs, setOrgs] = useState<NetworkOrg[]>([]);
  const [queue, setQueue] = useState<PriorityItem[]>([]);
  const [typeFilter, setTypeFilter] = useState("all");
  const [borrowingOnly, setBorrowingOnly] = useState(false);
  const [offlineMode, setOfflineMode] = useState(false);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    apiFetch<{ organizations: NetworkOrg[]; priority_queue: PriorityItem[] }>("/api/analytics/network").then((res) => {
      setOrgs(res.organizations);
      setQueue(res.priority_queue);
    });
  }, []);

  const filtered = orgs.filter((o) => {
    if (typeFilter !== "all" && o.org_type !== typeFilter) return false;
    if (borrowingOnly && o.borrowing_eligible_items === 0) return false;
    return true;
  });

  useEffect(() => {
    if (offlineMode || !mapContainerRef.current || filtered.length === 0) return;
    let mapInstance: import("leaflet").Map | null = null;
    let cancelled = false;

    import("leaflet").then((L) => {
      if (cancelled || !mapContainerRef.current) return;
      mapInstance = L.map(mapContainerRef.current).setView([18.63, 73.86], 11);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap (Synthetic Industrial Cluster)",
      }).addTo(mapInstance);

      const facA = filtered.find((o) => o.code === "ORG-FA");
      filtered.forEach((o) => {
        const color = o.code === "ORG-FA" ? "#EF4444" : o.org_type === "factory" ? "#2563EB" : o.org_type === "dealer" ? "#F59E0B" : "#22C55E";
        L.circleMarker([o.latitude, o.longitude], {
          radius: 9,
          color,
          fillColor: color,
          fillOpacity: 0.85,
        })
          .bindPopup(`<b>${o.name}</b><br/>Type: ${o.org_type}<br/>Shareable Units: ${o.shareable_inventory_units}<br/>Trust: ${Math.round(o.trust_score * 100)}%`)
          .addTo(mapInstance!);

        if (facA && o.id !== facA.id && o.shareable_inventory_units > 0) {
          L.polyline(
            [
              [o.latitude, o.longitude],
              [facA.latitude, facA.longitude],
            ],
            { color: "#3B82F6", dashArray: "5, 6", weight: 2, opacity: 0.65 }
          ).addTo(mapInstance!);
        }
      });
    });

    return () => {
      cancelled = true;
      if (mapInstance) mapInstance.remove();
    };
  }, [filtered, offlineMode]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <MapIcon className="w-6 h-6 text-blue-400" />
              Interactive Industrial Recovery Network Map
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Fictional Pune industrial cluster locations & simulated recovery routes. Switch to Local Synthetic Canvas if offline.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="rounded-lg border border-[#1E304F] bg-[#111C2E] px-2.5 py-1.5">
              <option value="all">All Nodes</option>
              <option value="factory">Factories</option>
              <option value="dealer">Suppliers / Dealers</option>
              <option value="workshop">Repair Workshops</option>
            </select>
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-[#1E304F] bg-[#111C2E]">
              <input type="checkbox" checked={borrowingOnly} onChange={(e) => setBorrowingOnly(e.target.checked)} />
              Borrowing Eligible
            </label>
            <button
              onClick={() => setOfflineMode((m) => !m)}
              className="px-3 py-1.5 rounded-lg border border-blue-500/40 bg-blue-500/10 text-blue-300 font-medium"
            >
              {offlineMode ? "Use Leaflet Tiles" : "Local Offline Map"}
            </button>
          </div>
        </div>

        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <div className="cmd-card overflow-hidden">
          {offlineMode ? (
            <div className="p-6 bg-[#0B1220]">
              <svg viewBox="0 0 800 380" className="w-full h-[380px] rounded-lg border border-[#1E304F]">
                {filtered.map((o) => {
                  const x = 100 + ((o.longitude - 73.65) / 0.65) * 600;
                  const y = 340 - ((o.latitude - 18.45) / 0.35) * 300;
                  const fill = o.code === "ORG-FA" ? "#EF4444" : o.org_type === "factory" ? "#2563EB" : o.org_type === "dealer" ? "#F59E0B" : "#22C55E";
                  return (
                    <g key={o.id}>
                      <circle cx={x} cy={y} r={9} fill={fill} />
                      <text x={x + 12} y={y + 4} fill="#E2E8F0" fontSize="10">
                        {o.code} ({o.shareable_inventory_units}u)
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          ) : (
            <div ref={mapContainerRef} className="w-full h-[420px]" />
          )}
        </div>

        <div className="cmd-card p-5 space-y-3 text-xs">
          <h2 className="text-sm font-bold">Network-Wide Emergency Priority Queue (Synthetic & Live)</h2>
          <div className="space-y-2">
            {queue.map((q) => (
              <div key={q.incident_code} className="flex flex-wrap items-center justify-between p-3 rounded-lg bg-[#0B1220] border border-[#1E304F]">
                <div>
                  <span className="font-mono font-bold text-blue-400">{q.incident_code}</span>
                  <span className="ml-2 font-semibold text-white">{q.title}</span>
                  <div className="text-slate-400">{q.organization_name} · Waiting {q.waiting_minutes}m</div>
                </div>
                <div className="font-mono font-bold text-amber-400">Priority Score: {q.priority_score}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
