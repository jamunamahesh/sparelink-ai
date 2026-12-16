"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { useApp } from "@/components/Providers";
import { apiFetch, setToken } from "@/lib/api";
import type { UserProfile } from "@/types";

export default function RegisterPage() {
  const router = useRouter();
  const { refreshUser, pushToast } = useApp();
  const [form, setForm] = useState({
    email: "",
    full_name: "",
    password: "",
    role: "maintenance_engineer",
    organization_name: "",
    org_type: "factory",
    city: "Pune",
    state: "Maharashtra",
  });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ access_token: string; user: UserProfile }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setToken(res.access_token);
      await refreshUser();
      pushToast({ title: "Organization Registered", description: res.user.organization_name || "", variant: "success" });
      router.push("/dashboard");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0B1220] text-slate-100 flex items-center justify-center p-4">
      <div className="max-w-lg w-full rounded-2xl border border-[#1E304F] bg-[#111C2E] p-6 sm:p-8 space-y-5">
        <Link href="/">
          <BrandLogo size={32} />
        </Link>
        <div>
          <h1 className="text-xl font-bold text-white">Register Industrial Organization</h1>
          <p className="text-xs text-slate-400 mt-1">Create an organization-isolated account on SpareLink AI.</p>
        </div>
        {error && <div className="p-3 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 text-xs">{error}</div>}
        <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-300">Full Name</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300">Work Email</label>
              <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-300">Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                <option value="maintenance_engineer">Maintenance Engineer</option>
                <option value="procurement_manager">Procurement Manager</option>
                <option value="storekeeper">Factory Storekeeper</option>
                <option value="supplier">Supplier</option>
                <option value="dispatcher">Dispatcher</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-300">Organization Type</label>
              <select value={form.org_type} onChange={(e) => setForm({ ...form, org_type: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white">
                <option value="factory">Manufacturing Factory</option>
                <option value="dealer">Spare-Part Dealer</option>
                <option value="workshop">Repair Workshop</option>
              </select>
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-300">Organization Name</label>
            <input required value={form.organization_name} onChange={(e) => setForm({ ...form, organization_name: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-300">City</label>
              <input required value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
            <div>
              <label className="text-xs text-slate-300">Password (min 6 chars)</label>
              <input type="password" required minLength={6} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full mt-1 rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-white" />
            </div>
          </div>
          <button disabled={loading} className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold">
            {loading ? "Creating..." : "Create Account"}
          </button>
        </form>
        <div className="text-xs text-slate-400 text-center">
          Already registered? <Link href="/login" className="text-blue-400 hover:underline">Sign In</Link>
        </div>
      </div>
    </div>
  );
}
