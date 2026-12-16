import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";

export default function HowItWorksPage() {
  return (
    <div className="min-h-screen bg-[#0B1220] text-slate-100">
      <header className="border-b border-[#1E304F] px-6 h-16 flex items-center justify-between max-w-6xl mx-auto">
        <Link href="/"><BrandLogo size={30} /></Link>
        <div className="flex gap-4 text-sm">
          <Link href="/about" className="text-slate-300 hover:text-white">About</Link>
          <Link href="/dashboard" className="text-blue-400 hover:underline">Command Center</Link>
        </div>
      </header>
      <main className="max-w-4xl mx-auto px-6 py-12 space-y-6">
        <h1 className="text-3xl font-bold text-white">System Architecture & Recovery Workflow</h1>
        <p className="text-slate-300 text-sm leading-relaxed">
          SpareLink AI combines a deterministic FastAPI recovery orchestrator, NetworkX industrial dependency graph, Google OR-Tools split-sourcing solver, atomic SQLite/PostgreSQL reservations, and a real-time Next.js command center.
        </p>
        <div className="space-y-3 text-xs">
          {[
            ["1. Intake & OCR Identification", "Emergency SOS accepts text, photos, barcodes/QR, or voice notes. Uncertainty flags ensure engineers verify extracted specs before matching."],
            ["2. Digital DNA & Hard Compatibility", "Canonical JSON + SHA-256 fingerprint hashes verify category, dimensions, seal types (e.g., 2RS vs ZZ), and ratings."],
            ["3. Safe-to-Share & Split Sourcing", "OR-Tools CP-SAT combines verified stock across multiple factories/dealers while honoring protected safety stock and parallel arrival times."],
            ["4. Dual Approvals & Atomic Reservations", "Technical + Procurement approvals unlock idempotent conditional DB reservations that prevent double-booking."],
            ["5. Self-Healing Replanning", "If a supplier cancels or delays, unaffected reservations are preserved while remaining units are re-optimized immediately."],
          ].map(([title, body]) => (
            <div key={title} className="rounded-xl border border-[#1E304F] bg-[#111C2E] p-4">
              <div className="font-semibold text-white text-sm">{title}</div>
              <p className="text-slate-400 mt-1">{body}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
