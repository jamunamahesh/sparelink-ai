"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, LogIn, ShieldCheck } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { useApp } from "@/components/Providers";
import { apiFetch } from "@/lib/api";

interface DemoAccount {
  email: string;
  full_name: string;
  role: string;
  organization_name: string;
}

export default function LoginPage() {
  const router = useRouter();
  const { loginWithCredentials, pushToast } = useApp();
  const [email, setEmail] = useState("engineer@factorya.demo");
  const [password, setPassword] = useState("DemoPass@123");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);

  useEffect(() => {
    apiFetch<{ accounts: DemoAccount[] }>("/api/auth/demo-accounts")
      .then((res) => setDemoAccounts(res.accounts))
      .catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const user = await loginWithCredentials(email, password);
      pushToast({ title: "Signed In", description: `${user.full_name} (${user.role})`, variant: "success" });
      if (user.role === "supplier") router.push("/supplier");
      else if (user.role === "admin") router.push("/admin");
      else router.push("/dashboard");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  async function quickLogin(demoEmail: string) {
    setEmail(demoEmail);
    setPassword("DemoPass@123");
    setSubmitting(true);
    setError(null);
    try {
      const user = await loginWithCredentials(demoEmail, "DemoPass@123");
      pushToast({ title: "Demo Login", description: `${user.full_name}`, variant: "success" });
      if (user.role === "supplier") router.push("/supplier");
      else if (user.role === "admin") router.push("/admin");
      else router.push("/dashboard");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0B1220] text-slate-100 flex items-center justify-center p-4">
      <div className="max-w-4xl w-full grid md:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-[#1E304F] bg-[#111C2E] p-6 sm:p-8 space-y-6">
          <Link href="/">
            <BrandLogo size={34} />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-white">Sign In to Command Center</h1>
            <p className="text-xs text-slate-400 mt-1">
              JWT-authenticated, role-isolated industrial recovery portal.
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 text-xs">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-[#1E304F] bg-[#0B1220] px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-60"
            >
              <LogIn className="w-4 h-4" />
              {submitting ? "Authenticating..." : "Sign In"}
            </button>
          </form>

          <div className="text-xs text-slate-400 flex justify-between pt-2 border-t border-[#1E304F]">
            <span>Need a new organization?</span>
            <Link href="/register" className="text-blue-400 hover:underline">Register Organization</Link>
          </div>
        </div>

        <div className="rounded-2xl border border-[#1E304F] bg-[#111C2E] p-6 space-y-4">
          <div className="flex items-center gap-2 text-amber-400 text-xs font-semibold uppercase">
            <ShieldCheck className="w-4 h-4" />
            Seeded Demo Role Accounts (Password: DemoPass@123)
          </div>
          <p className="text-xs text-slate-400">
            Click any role below to sign in instantly and test role-based approvals, inventory isolation, and self-healing replanning.
          </p>
          <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
            {demoAccounts.map((acc) => (
              <button
                key={acc.email}
                onClick={() => quickLogin(acc.email)}
                disabled={submitting}
                className="w-full text-left p-3 rounded-xl border border-[#1E304F] bg-[#0B1220] hover:border-blue-500/60 transition-colors flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-white truncate">{acc.full_name}</div>
                  <div className="text-[11px] text-slate-400 truncate">{acc.organization_name}</div>
                  <div className="text-[11px] font-mono text-blue-400 mt-0.5">{acc.email}</div>
                </div>
                <span className="shrink-0 px-2 py-1 rounded bg-blue-500/15 text-blue-300 text-[10px] font-mono uppercase">
                  {acc.role.replace("_", " ")}
                </span>
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2 text-[11px] text-slate-500 pt-1">
            <Lock className="w-3.5 h-3.5" />
            Backend enforces bcrypt password verification & JWT RBAC on every request.
          </div>
        </div>
      </div>
    </div>
  );
}
