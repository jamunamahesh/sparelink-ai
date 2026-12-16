"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  Boxes,
  CheckCircle2,
  Clock,
  Cpu,
  Factory,
  Fingerprint,
  GitBranch,
  Leaf,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { formatINR } from "@/lib/utils";

const STEPS = [
  { step: "01", title: "Raise Emergency SOS", desc: "Capture failed part details via text, photo OCR, barcode, QR, or voice." },
  { step: "02", title: "Digital DNA & Discovery", desc: "Generate canonical technical fingerprint and filter out incompatible or expired stock." },
  { step: "03", title: "Safe-to-Share & Split Sourcing", desc: "Combine verified surplus from nearby factories and dealers without breaching safety stock." },
  { step: "04", title: "Approve, Reserve & Self-Heal", desc: "Dual human approvals, atomic locks, parallel dispatch, and instant replanning on cancellations." },
];

const AGENTS = [
  { name: "Identification Agent", desc: "Extracts part codes & tolerances via OCR/text parsers with explicit uncertainty flags." },
  { name: "Discovery Agent", desc: "Searches nearby factories, dealers, and dormant stores within privacy boundaries." },
  { name: "Compatibility Agent", desc: "Evaluates Digital DNA constraints and blocks mismatched seals, bores, or ratings." },
  { name: "Supplier & Trust Agent", desc: "Validates physical confirmations, expiry windows, and Safe-to-Share ceilings." },
  { name: "Logistics Agent", desc: "Models the Industrial Recovery Graph and coordinates parallel multi-origin ETAs." },
  { name: "Economic Optimization Agent", desc: "Solves constrained split sourcing minimizing part + freight + downtime loss." },
];

export default function LandingPage() {
  const [hourlyLoss, setHourlyLoss] = useState(50000);
  const [traditionalHours, setTraditionalHours] = useState(24);
  const [sparelinkMinutes, setSparelinkMinutes] = useState(45);

  const baselineLoss = hourlyLoss * traditionalHours;
  const projectedLoss = Math.round(hourlyLoss * (sparelinkMinutes / 60));
  const illustrativeSavings = Math.max(0, baselineLoss - projectedLoss);

  return (
    <div className="min-h-screen bg-[#0B1220] text-slate-100">
      {/* Navbar */}
      <header className="border-b border-[#1E304F] bg-[#0B1220]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <BrandLogo size={34} />
          <nav className="hidden md:flex items-center gap-6 text-sm text-slate-300">
            <a href="#how-it-works" className="hover:text-white">How It Works</a>
            <a href="#innovations" className="hover:text-white">Innovations</a>
            <a href="#calculator" className="hover:text-white">Savings Calculator</a>
            <Link href="/how-it-works" className="hover:text-white">Architecture</Link>
            <Link href="/about" className="hover:text-white">Sustainability & Model</Link>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link href="/login" className="px-3.5 py-2 rounded-lg text-sm font-medium text-slate-200 hover:bg-[#111C2E]">
              Login
            </Link>
            <Link href="/register" className="px-4 py-2 rounded-lg text-sm font-semibold bg-blue-600 hover:bg-blue-500 text-white">
              Register
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16 pb-20 grid lg:grid-cols-12 gap-10 items-center">
        <div className="lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs font-medium">
            <Activity className="w-3.5 h-3.5" />
            Agentic AI-Powered Adaptive Industrial Recovery Network
          </div>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white leading-[1.08]">
            Industrial Downtime Ends Here.
          </h1>
          <p className="text-xl text-amber-400 font-semibold">
            We don&apos;t just find parts. We restart industries.
          </p>
          <p className="text-slate-300 text-base sm:text-lg max-w-2xl leading-relaxed">
            When critical machinery fails, SpareLink AI identifies exact compatible spare parts via Digital DNA,
            discovers safe-to-share inventory across nearby factories and suppliers, runs downtime-aware split-sourcing optimization,
            and automatically self-heals recovery plans if a supplier cancels.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/sos"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold text-sm shadow-lg shadow-red-900/30"
            >
              <AlertTriangle className="w-4 h-4" />
              Raise Emergency SOS
            </Link>
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm"
            >
              Explore Platform
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl border border-[#1E304F] bg-[#111C2E] hover:bg-[#18263E] text-slate-200 font-medium text-sm"
            >
              Demo Role Login
            </Link>
          </div>
        </div>

        {/* Interactive Network Preview Card */}
        <div className="lg:col-span-5">
          <div className="rounded-2xl border border-[#1E304F] bg-[#111C2E] p-6 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono uppercase tracking-wider text-blue-400">
                Illustrative Recovery Scenario (SL-001)
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[11px] font-semibold">
                SELF-HEALING READY
              </span>
            </div>
            <div className="p-4 rounded-xl bg-[#0B1220] border border-[#1E304F] space-y-2">
              <div className="text-xs text-slate-400">Requirement: 10× Bearing 6205-2RS (25×52×15mm)</div>
              <div className="flex justify-between items-baseline">
                <span className="text-sm font-semibold text-white">Parallel Split-Sourcing Allocation</span>
                <span className="text-xs font-mono text-emerald-400">30m sourcing + 15m install</span>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-2 text-xs">
                <div className="p-2.5 rounded-lg bg-[#111C2E] border border-[#1E304F]">
                  <div className="text-slate-400">Factory B</div>
                  <div className="font-bold text-white mt-0.5">4 units · 15m</div>
                </div>
                <div className="p-2.5 rounded-lg bg-[#111C2E] border border-[#1E304F]">
                  <div className="text-slate-400">Factory C</div>
                  <div className="font-bold text-white mt-0.5">3 units · 20m</div>
                </div>
                <div className="p-2.5 rounded-lg bg-[#111C2E] border border-amber-500/40">
                  <div className="text-amber-400">Supplier D → E</div>
                  <div className="font-bold text-white mt-0.5">3 units · 30→40m</div>
                </div>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1E304F]">
                <div className="text-slate-400">Hypothetical 24h Baseline</div>
                <div className="text-lg font-bold text-red-400 mt-0.5">₹12,00,000</div>
              </div>
              <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1E304F]">
                <div className="text-slate-400">Projected Restart Loss</div>
                <div className="text-lg font-bold text-emerald-400 mt-0.5">₹37,500</div>
              </div>
            </div>
            <p className="text-[11px] text-slate-400">
              * Synthetic demonstration model. All platform optimizations run live on persistent inventory & approval records.
            </p>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-t border-[#1E304F] bg-[#111C2E]/40 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <h2 className="text-2xl sm:text-3xl font-bold text-white">How SpareLink AI Recovers Production</h2>
          <p className="mt-2 text-slate-400 max-w-2xl text-sm">
            A deterministic recovery state machine with bounded AI assistance and mandatory human engineering & procurement approvals.
          </p>
          <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {STEPS.map((s) => (
              <div key={s.step} className="rounded-xl border border-[#1E304F] bg-[#111C2E] p-5 space-y-2">
                <div className="text-xs font-mono font-bold text-blue-400">STEP {s.step}</div>
                <div className="font-semibold text-white">{s.title}</div>
                <p className="text-xs text-slate-400 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5 Flagship Innovations */}
      <section id="innovations" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <h2 className="text-2xl sm:text-3xl font-bold text-white">Five Flagship Innovations</h2>
        <div className="mt-8 grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {[
            { icon: RefreshCw, title: "Self-Healing Recovery Engine", desc: "Detects supplier cancellations or delays, preserves unaffected reservations, and re-optimizes replacement stock automatically." },
            { icon: GitBranch, title: "Multi-Factory Split-Sourcing", desc: "Combines fragmented surplus across factories and dealers via Google OR-Tools integer programming with parallel ETA modeling." },
            { icon: ShieldCheck, title: "Safe-to-Share Inventory Engine", desc: "Strictly protects internal safety stock and committed demand so lending factories never induce self-shortages." },
            { icon: Fingerprint, title: "Spare Part Digital DNA", desc: "Canonical technical fingerprints with SHA-256 hashes and hard-constraint verification that reject dimension/seal mismatches." },
            { icon: Clock, title: "Downtime-Aware Economic Optimizer", desc: "Minimizes part cost + transport + installation + hourly production downtime loss instead of naive unit price." },
            { icon: Cpu, title: "Six-Agent AI Orchestration", desc: "Specialized Identification, Discovery, Compatibility, Trust, Logistics, and Optimization agents under deterministic control." },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="rounded-xl border border-[#1E304F] bg-[#111C2E] p-5 space-y-2.5">
                <Icon className="w-6 h-6 text-blue-400" />
                <div className="font-semibold text-white">{item.title}</div>
                <p className="text-xs text-slate-400 leading-relaxed">{item.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Six-Agent Overview */}
      <section className="border-t border-[#1E304F] bg-[#111C2E]/40 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="flex items-center gap-2 text-blue-400 text-xs font-mono uppercase">
            <Bot className="w-4 h-4" /> Multi-Agent Architecture
          </div>
          <h2 className="mt-1 text-2xl sm:text-3xl font-bold text-white">Six-Agent Recovery Orchestration</h2>
          <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {AGENTS.map((a) => (
              <div key={a.name} className="rounded-xl border border-[#1E304F] bg-[#0B1220] p-4">
                <div className="font-semibold text-sm text-white">{a.name}</div>
                <p className="mt-1 text-xs text-slate-400">{a.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interactive Downtime Savings Calculator */}
      <section id="calculator" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="rounded-2xl border border-[#1E304F] bg-[#111C2E] p-6 sm:p-8 grid lg:grid-cols-2 gap-8 items-center">
          <div className="space-y-4">
            <h2 className="text-2xl font-bold text-white">Interactive Downtime Savings Calculator</h2>
            <p className="text-xs text-slate-400">
              Model hypothetical production recovery savings based on your hourly line stoppage cost and projected restart duration.
            </p>
            <div className="space-y-3 text-sm">
              <label className="block">
                <span className="text-slate-300 text-xs">Hourly Production Loss ({formatINR(hourlyLoss)}/hr)</span>
                <input
                  type="range"
                  min={5000}
                  max={200000}
                  step={5000}
                  value={hourlyLoss}
                  onChange={(e) => setHourlyLoss(Number(e.target.value))}
                  className="w-full mt-1 accent-blue-500"
                />
              </label>
              <label className="block">
                <span className="text-slate-300 text-xs">Traditional Sourcing Baseline ({traditionalHours} hours)</span>
                <input
                  type="range"
                  min={4}
                  max={72}
                  step={1}
                  value={traditionalHours}
                  onChange={(e) => setTraditionalHours(Number(e.target.value))}
                  className="w-full mt-1 accent-amber-500"
                />
              </label>
              <label className="block">
                <span className="text-slate-300 text-xs">Projected Parallel Recovery ({sparelinkMinutes} minutes)</span>
                <input
                  type="range"
                  min={20}
                  max={240}
                  step={5}
                  value={sparelinkMinutes}
                  onChange={(e) => setSparelinkMinutes(Number(e.target.value))}
                  className="w-full mt-1 accent-emerald-500"
                />
              </label>
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="p-4 rounded-xl bg-[#0B1220] border border-[#1E304F]">
              <div className="text-xs text-slate-400">Baseline Downtime Loss</div>
              <div className="text-2xl font-bold text-red-400 mt-1">{formatINR(baselineLoss)}</div>
            </div>
            <div className="p-4 rounded-xl bg-[#0B1220] border border-[#1E304F]">
              <div className="text-xs text-slate-400">Projected Downtime Loss</div>
              <div className="text-2xl font-bold text-blue-400 mt-1">{formatINR(projectedLoss)}</div>
            </div>
            <div className="sm:col-span-2 p-5 rounded-xl bg-emerald-950/30 border border-emerald-500/40">
              <div className="text-xs text-emerald-300 uppercase font-semibold">Hypothetical Gross Downtime Savings</div>
              <div className="text-3xl font-extrabold text-emerald-400 mt-1">{formatINR(illustrativeSavings)}</div>
            </div>
          </div>
        </div>
      </section>

      {/* Benefits, Sustainability, Business Model */}
      <section className="border-t border-[#1E304F] bg-[#111C2E]/40 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 grid md:grid-cols-3 gap-6">
          <div className="rounded-xl border border-[#1E304F] bg-[#0B1220] p-6 space-y-3">
            <Factory className="w-6 h-6 text-blue-400" />
            <h3 className="font-semibold text-white">For Factories & MSMEs</h3>
            <ul className="text-xs text-slate-400 space-y-1.5">
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" /> Unlock nearby verified spare stock in minutes</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" /> Monetize dormant stores via mutual-aid lending</li>
              <li className="flex gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" /> Strict safety-stock & privacy isolation</li>
            </ul>
          </div>
          <div className="rounded-xl border border-[#1E304F] bg-[#0B1220] p-6 space-y-3">
            <Leaf className="w-6 h-6 text-emerald-400" />
            <h3 className="font-semibold text-white">Circular Sustainability (SDG 8, 9, 12)</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Designed to reduce emergency air-freight waste, reactivate dormant spare inventory, and strengthen MSME manufacturing resilience without fabricating unverified impact claims.
            </p>
          </div>
          <div className="rounded-xl border border-[#1E304F] bg-[#0B1220] p-6 space-y-3">
            <Boxes className="w-6 h-6 text-amber-400" />
            <h3 className="font-semibold text-white">Business Model Channels</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Factory SaaS subscriptions, verified emergency transaction commissions, premium predictive analytics, logistics coordination, and ERP adapters.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[#1E304F] py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-400">
          <div className="flex items-center gap-3">
            <BrandLogo size={26} />
            <span>· Local-First Industrial Recovery Platform</span>
          </div>
          <div className="flex gap-5">
            <Link href="/about" className="hover:text-white">About</Link>
            <Link href="/how-it-works" className="hover:text-white">How It Works</Link>
            <Link href="/login" className="hover:text-white">Login</Link>
            <Link href="/dashboard" className="hover:text-white">Command Center</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
