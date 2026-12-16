"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Bot,
  Boxes,
  CheckCircle2,
  Cpu,
  Fingerprint,
  GitBranch,
  History,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Menu,
  Moon,
  Network,
  PackageCheck,
  QrCode,
  RefreshCw,
  Repeat,
  Shield,
  Sliders,
  Sun,
  Truck,
  Upload,
  Users,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { useApp } from "@/components/Providers";
import { apiFetch, getWsUrl } from "@/lib/api";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  roles?: string[];
  badge?: string;
}

const NAV_GROUPS: Array<{ group: string; items: NavItem[] }> = [
  {
    group: "Factory Command",
    items: [
      { label: "Command Center", href: "/dashboard", icon: LayoutDashboard },
      { label: "Raise Emergency SOS", href: "/sos", icon: AlertTriangle, badge: "SOS" },
      { label: "AI Identification", href: "/identification", icon: Cpu },
      { label: "Digital DNA Compare", href: "/digital-dna", icon: Fingerprint },
      { label: "Match Results & Rescue", href: "/matches", icon: CheckCircle2 },
      { label: "Recovery Plans", href: "/plans", icon: Activity },
      { label: "Self-Healing Control", href: "/recovery-control", icon: RefreshCw },
      { label: "Recovery Graph", href: "/graph", icon: GitBranch },
      { label: "AI Command Center", href: "/ai-command", icon: Bot },
      { label: "What-If Simulator", href: "/simulator", icon: Sliders },
      { label: "Human Approvals", href: "/approvals", icon: Shield },
      { label: "Delivery & OTP", href: "/deliveries", icon: Truck },
      { label: "Incident History", href: "/incidents", icon: History },
      { label: "Impact Analytics", href: "/analytics", icon: BarChart3 },
    ],
  },
  {
    group: "Supplier & Inventory",
    items: [
      { label: "Supplier Portal", href: "/supplier", icon: PackageCheck },
      { label: "Inventory Management", href: "/inventory", icon: Boxes },
      { label: "Hidden Inventory Import", href: "/inventory/import", icon: Upload },
      { label: "Safe-to-Share Engine", href: "/safe-to-share", icon: Shield },
      { label: "Mutual Aid & Lending", href: "/lending", icon: Repeat },
    ],
  },
  {
    group: "Network & Governance",
    items: [
      { label: "Network Map", href: "/network-map", icon: MapIcon },
      { label: "Recovery Copilot", href: "/copilot", icon: Bot },
      { label: "Digital Passports", href: "/passports", icon: QrCode },
      { label: "Benchmarking", href: "/benchmark", icon: Network },
      { label: "Admin Governance", href: "/admin", icon: Users, roles: ["admin"] },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loadingAuth, theme, toggleTheme, logout, loginWithCredentials, pushToast } = useApp();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [resetting, setResetting] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<Array<{ email: string; role: string; full_name: string }>>([]);

  useEffect(() => {
    if (!user) return;
    apiFetch<{ unread_count: number }>("/api/notifications")
      .then((res) => setUnreadCount(res.unread_count))
      .catch(() => {});
    apiFetch<{ accounts: Array<{ email: string; role: string; full_name: string }> }>("/api/auth/demo-accounts")
      .then((res) => setDemoAccounts(res.accounts))
      .catch(() => {});
  }, [user, pathname]);

  useEffect(() => {
    if (!user?.organization_id || typeof window === "undefined") return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(getWsUrl(user.organization_id));
      ws.onmessage = () => {
        apiFetch<{ unread_count: number }>("/api/notifications")
          .then((res) => setUnreadCount(res.unread_count))
          .catch(() => {});
      };
    } catch {
      // Fallback to REST notification fetches
    }
    return () => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.close();
    };
  }, [user?.organization_id]);

  async function handleDemoReset() {
    setResetting(true);
    try {
      await apiFetch("/api/demo/reset", { method: "POST" });
      pushToast({ title: "Demo Environment Reset", description: "Flagship SL-001 and 100+ inventory items restored.", variant: "success" });
      router.refresh();
      window.location.reload();
    } catch (err) {
      pushToast({ title: "Reset Failed", description: (err as Error).message, variant: "error" });
    } finally {
      setResetting(false);
    }
  }

  async function handleQuickSwitch(email: string) {
    try {
      const nextUser = await loginWithCredentials(email, "DemoPass@123");
      pushToast({ title: `Switched Role: ${nextUser.role}`, description: nextUser.full_name, variant: "info" });
      router.refresh();
    } catch (err) {
      pushToast({ title: "Role Switch Failed", description: (err as Error).message, variant: "error" });
    }
  }

  if (loadingAuth) {
    return (
      <div className="min-h-screen bg-[#0B1220] text-slate-200 flex items-center justify-center">
        <div className="animate-pulse flex items-center gap-3 text-sm">
          <div className="w-3 h-3 rounded-full bg-blue-500" />
          Initializing SpareLink AI Command Center...
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-slate-50 dark:bg-[#0B1220] flex flex-col items-center justify-center p-6 text-center">
        <BrandLogo size={44} />
        <h2 className="mt-6 text-xl font-semibold">Authentication Required</h2>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400 max-w-md">
          Sign in with your industrial role credentials or use one of the seeded demo accounts to access the Command Center.
        </p>
        <div className="mt-6 flex gap-3">
          <Link href="/login" className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium">
            Go to Login
          </Link>
          <Link href="/" className="px-5 py-2.5 rounded-lg border border-slate-300 dark:border-[#1E304F] text-sm font-medium">
            Back Home
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex bg-slate-100 dark:bg-[#0B1220] text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-slate-200 dark:border-[#1E304F] bg-white dark:bg-[#111C2E] transition-all duration-200 lg:static ${
          collapsed ? "w-16" : "w-64"
        } ${mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"}`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-200 dark:border-[#1E304F]">
          <Link href="/" className="overflow-hidden">
            <BrandLogo size={30} showText={!collapsed} />
          </Link>
          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-md hover:bg-slate-200 dark:hover:bg-[#18263E]"
            aria-label="Close navigation"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-5">
          {NAV_GROUPS.map((grp) => {
            const visibleItems = grp.items.filter((it) => !it.roles || it.roles.includes(user.role));
            if (visibleItems.length === 0) return null;
            return (
              <div key={grp.group}>
                {!collapsed && (
                  <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    {grp.group}
                  </div>
                )}
                <div className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => setMobileOpen(false)}
                        className={`flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium transition-colors ${
                          active
                            ? "bg-blue-600 text-white"
                            : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-[#18263E]"
                        }`}
                        title={collapsed ? item.label : undefined}
                      >
                        <Icon className="w-4 h-4 shrink-0" />
                        {!collapsed && <span className="truncate flex-1">{item.label}</span>}
                        {!collapsed && item.badge && (
                          <span className="px-1.5 py-0.5 text-[10px] font-bold rounded bg-red-500 text-white">
                            {item.badge}
                          </span>
                        )}
                      </Link>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-[#1E304F] text-xs">
          {!collapsed && (
            <div className="mb-2 px-1">
              <div className="font-semibold truncate">{user.full_name}</div>
              <div className="text-[11px] text-blue-500 uppercase font-mono">{user.role.replace("_", " ")}</div>
              <div className="text-[11px] text-slate-400 truncate">{user.organization_name}</div>
            </div>
          )}
          <button
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="w-full flex items-center justify-center gap-2 px-2.5 py-2 rounded-lg bg-slate-100 dark:bg-[#18263E] hover:bg-red-500/15 hover:text-red-400 transition-colors"
          >
            <LogOut className="w-4 h-4" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 lg:px-6 border-b border-slate-200 dark:border-[#1E304F] bg-white/90 dark:bg-[#111C2E]/90 backdrop-blur flex items-center justify-between gap-3 sticky top-0 z-30">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-[#18263E]"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <button
              onClick={() => setCollapsed((c) => !c)}
              className="hidden lg:inline-flex p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-[#18263E]"
              aria-label="Toggle sidebar"
            >
              <Menu className="w-4 h-4" />
            </button>
            <Link
              href="/sos"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-semibold shadow-sm"
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              Raise SOS
            </Link>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {demoAccounts.length > 0 && (
              <select
                aria-label="Demo Role Switcher"
                value={user.email}
                onChange={(e) => handleQuickSwitch(e.target.value)}
                className="text-xs rounded-lg border border-slate-300 dark:border-[#1E304F] bg-slate-50 dark:bg-[#0B1220] px-2.5 py-1.5 max-w-[200px]"
              >
                {demoAccounts.map((acc) => (
                  <option key={acc.email} value={acc.email}>
                    {acc.role}: {acc.email.split("@")[0]}
                  </option>
                ))}
              </select>
            )}

            <button
              onClick={handleDemoReset}
              disabled={resetting}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-500 hover:bg-amber-500/20 text-xs font-medium"
              title="Reset SL-001 Demo Dataset"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${resetting ? "animate-spin" : ""}`} />
              <span className="hidden sm:inline">Reset Demo</span>
            </button>

            <Link
              href="/notifications"
              className="relative p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-[#18263E]"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </Link>

            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-[#18263E]"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
