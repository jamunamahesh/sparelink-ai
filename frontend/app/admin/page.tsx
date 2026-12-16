"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Users } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";

interface AdminData {
  organizations: Array<{ id: number; code: string; name: string; org_type: string; city: string; verified: boolean; trust_score: number }>;
  users: Array<{ id: number; email: string; full_name: string; role: string; is_active: boolean }>;
  audit_logs: Array<{ id: number; action: string; entity_type: string; entity_id: string; created_at: string }>;
}

export default function AdminPage() {
  const { user, pushToast } = useApp();
  const [data, setData] = useState<AdminData | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function load() {
    setErr(null);
    try {
      const res = await apiFetch<AdminData>("/api/admin/overview");
      setData(res);
    } catch (e) {
      setErr((e as Error).message);
    }
  }

  useEffect(() => {
    load();
  }, [user?.role]);

  async function toggleVerify(id: number, verified: boolean) {
    await apiFetch(`/api/admin/organizations/${id}/verify`, { method: "PATCH", body: JSON.stringify({ verified }) });
    await load();
    pushToast({ title: "Organization Verification Updated", variant: "success" });
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Users className="w-6 h-6 text-blue-400" />
            Admin Governance, Organization Verification & Audit Logs
          </h1>
        </div>

        {err ? (
          <div className="cmd-card p-5 text-xs text-amber-300">
            {err}. Switch to <code className="text-white">admin</code> role in the top bar to access governance controls.
          </div>
        ) : (
          data && (
            <div className="space-y-6 text-xs">
              <div className="cmd-card p-5 overflow-x-auto">
                <h2 className="text-sm font-bold mb-3">Participating Organizations ({data.organizations.length})</h2>
                <table className="w-full text-left">
                  <thead className="text-slate-400 border-b border-[#1E304F]">
                    <tr>
                      <th className="py-2 pr-4">Code</th>
                      <th className="py-2 pr-4">Organization</th>
                      <th className="py-2 pr-4">Type</th>
                      <th className="py-2 pr-4">Trust</th>
                      <th className="py-2">Verification</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1E304F]/60">
                    {data.organizations.map((o) => (
                      <tr key={o.id}>
                        <td className="py-2 pr-4 font-mono">{o.code}</td>
                        <td className="py-2 pr-4 font-semibold text-white">{o.name}</td>
                        <td className="py-2 pr-4 uppercase">{o.org_type}</td>
                        <td className="py-2 pr-4">{Math.round(o.trust_score * 100)}%</td>
                        <td className="py-2">
                          <button
                            onClick={() => toggleVerify(o.id, !o.verified)}
                            className={`px-2.5 py-1 rounded inline-flex items-center gap-1 font-semibold ${o.verified ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"}`}
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" /> {o.verified ? "Verified" : "Verify Now"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="cmd-card p-5 overflow-x-auto">
                <h2 className="text-sm font-bold mb-3">Security & Workflow Audit Trail</h2>
                <table className="w-full text-left">
                  <thead className="text-slate-400 border-b border-[#1E304F]">
                    <tr>
                      <th className="py-2 pr-4">Action</th>
                      <th className="py-2 pr-4">Entity</th>
                      <th className="py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1E304F]/60">
                    {data.audit_logs.slice(0, 20).map((a) => (
                      <tr key={a.id}>
                        <td className="py-2 pr-4 font-mono text-blue-400">{a.action}</td>
                        <td className="py-2 pr-4">{a.entity_type} #{a.entity_id}</td>
                        <td className="py-2 text-slate-400">{new Date(a.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )
        )}
      </div>
    </AppShell>
  );
}
