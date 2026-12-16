import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";

export default function AboutPage() {
  return (
    <div className="min-h-screen bg-[#0B1220] text-slate-100">
      <header className="border-b border-[#1E304F] px-6 h-16 flex items-center justify-between max-w-6xl mx-auto">
        <Link href="/"><BrandLogo size={30} /></Link>
        <div className="flex gap-4 text-sm">
          <Link href="/how-it-works" className="text-slate-300 hover:text-white">How It Works</Link>
          <Link href="/login" className="text-blue-400 hover:underline">Sign In</Link>
        </div>
      </header>
      <main className="max-w-4xl mx-auto px-6 py-12 space-y-8">
        <h1 className="text-3xl font-bold text-white">About SpareLink AI</h1>
        <p className="text-slate-300 leading-relaxed">
          SpareLink AI is an Agentic AI-Powered Adaptive Industrial Recovery Network built to answer one urgent question during unplanned machinery stoppages:
          <strong className="text-white"> &ldquo;What is the fastest, safest, and most economical feasible way to restart a failed production line?&rdquo;</strong>
        </p>
        <div className="grid md:grid-cols-2 gap-5">
          <div className="rounded-xl border border-[#1E304F] bg-[#111C2E] p-5 space-y-2">
            <h2 className="font-semibold text-white">Sustainability & Circular Manufacturing</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Aligned with UN SDG 8 (Decent Work & Economic Growth), SDG 9 (Industry, Innovation & Infrastructure), and SDG 12 (Responsible Consumption & Production), SpareLink AI reactivates dormant spare-part stock across industrial clusters while keeping protected safety stock untouched.
            </p>
          </div>
          <div className="rounded-xl border border-[#1E304F] bg-[#111C2E] p-5 space-y-2">
            <h2 className="font-semibold text-white">Transparent Boundaries</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              SpareLink AI runs completely locally with zero mandatory paid APIs or cloud dependencies. AI agents never certify engineering safety or commit financial transactions on their own; human engineering and procurement approvals remain strictly enforced.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
